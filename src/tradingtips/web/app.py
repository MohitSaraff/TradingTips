"""The TradingTips website: FastAPI pages and JSON endpoints, with no AI involved."""

from __future__ import annotations

import base64
import secrets
import time as clock
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

from tradingtips.agent.concepts import CONCEPTS
from tradingtips.data.market import BENCHMARK_TICKER, IST
from tradingtips.disclaimer import DISCLAIMER
from tradingtips.swing import SETUP_LABELS, STAKE
from tradingtips.web.analysis import (
    breakouts_now,
    clean,
    live_row,
    market_open,
    replay_curve,
    replay_summary,
    setup_progress,
    symbol,
    trades_records,
)
from tradingtips.web.service import REPLAY_MONTHS, Service

HERE = Path(__file__).parent
PAGES = {
    "dashboard": ("/", "Dashboard"),
    "breakouts": ("/breakouts", "Breaking out"),
    "screener": ("/screener", "Screener"),
    "track": ("/track-record", "Track record"),
    "long_term": ("/long-term", "Long-term"),
    "learn": ("/learn", "Learn"),
    "about": ("/about", "About"),
}


def password_ok(header: str, password: str) -> bool:
    """Check an HTTP Basic ``Authorization`` header; any user name is accepted."""
    scheme, _, encoded = header.partition(" ")
    if scheme.lower() != "basic":
        return False
    try:
        given = base64.b64decode(encoded, validate=True).decode().partition(":")[2]
    except ValueError:
        return False
    return secrets.compare_digest(given.encode(), password.encode())


def create_app(service: Service, start: bool = True, password: str | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if start:
            service.start()
        yield
        service.stop()

    app = FastAPI(title="TradingTips", docs_url=None, redoc_url=None, lifespan=lifespan)
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    templates = Jinja2Templates(directory=HERE / "templates")

    if password:

        @app.middleware("http")
        async def require_password(request: Request, call_next):
            if request.url.path == "/api/health" or password_ok(
                request.headers.get("authorization", ""), password
            ):
                return await call_next(request)
            return Response(
                "A password is needed to open this site.",
                status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="TradingTips", charset="UTF-8"'},
            )

    def page(request: Request, name: str, **extra: Any) -> HTMLResponse:
        context = {
            "page": name,
            "pages": PAGES,
            "title": PAGES.get(name, ("", ""))[1],
            "disclaimer": DISCLAIMER,
            "symbols": sorted(symbol(t) for t in service.tickers),
            **extra,
        }
        return templates.TemplateResponse(request, f"{name}.html", context)

    @app.exception_handler(StarletteHTTPException)
    async def not_found(request: Request, exc: StarletteHTTPException):
        path = request.url.path
        if exc.status_code != 404 or path.startswith(("/api/", "/static/")):
            return await http_exception_handler(request, exc)
        response = page(request, "not_found", message=exc.detail)
        response.status_code = 404
        return response

    def require_daily():
        if service.daily is None:
            error = service.errors.get("daily")
            raise HTTPException(503, error or "Market data is still loading. Try again shortly.")
        return service.daily

    def status() -> dict[str, Any]:
        daily, live = service.daily, service.live
        bench = service.quote(BENCHMARK_TICKER)
        return clean(
            {
                "daily_date": daily.date if daily else None,
                "loaded_at": daily.loaded_at if daily else None,
                "live_session": bench["session"] if bench else None,
                "live_time": bench["time"] if bench else None,
                "live_fetched_at": live.fetched_at if live else None,
                "market_open": market_open(datetime.now(IST)),
                "now": clock.time(),
                "errors": service.errors,
            }
        )

    # --- pages --------------------------------------------------------------------------------

    @app.get("/", response_class=HTMLResponse)
    def dashboard(request: Request):
        return page(request, "dashboard")

    @app.get("/breakouts", response_class=HTMLResponse)
    def breakouts(request: Request):
        return page(request, "breakouts")

    @app.get("/screener", response_class=HTMLResponse)
    def screener(request: Request):
        return page(request, "screener", labels=SETUP_LABELS)

    @app.get("/stock/{name:path}", response_class=HTMLResponse)
    def stock(request: Request, name: str):
        name = name.upper().removesuffix(".NS")
        if service.daily is not None and service.resolve(name) is None:
            raise HTTPException(404, f"{name} is not in the Nifty 50 or Nifty Midcap 150 lists.")
        return page(request, "stock", symbol=name)

    @app.get("/track-record", response_class=HTMLResponse)
    def track(request: Request):
        return page(request, "track", months=REPLAY_MONTHS, stake=STAKE)

    @app.get("/long-term", response_class=HTMLResponse)
    def long_term(request: Request):
        return page(request, "long_term")

    @app.get("/learn", response_class=HTMLResponse)
    def learn(request: Request):
        return page(request, "learn", concepts=CONCEPTS)

    @app.get("/about", response_class=HTMLResponse)
    def about(request: Request):
        return page(request, "about", settings=service.settings, stake=STAKE, labels=SETUP_LABELS)

    # --- JSON ---------------------------------------------------------------------------------

    @app.get("/api/health")
    def health():
        return {"ok": service.daily is not None, **status()}

    @app.get("/api/overview")
    def overview():
        daily = require_daily()
        bench = service.quote(BENCHMARK_TICKER)
        market = dict(daily.market)
        if market.get("available") and bench and bench["session"] > market["date"]:
            market["live"] = {
                "price": bench["price"],
                "time": bench["time"],
                "change": bench["price"] / market["close"] - 1,
            }
        setups = [
            {**s, "progress": setup_progress(s, service.quote(s["ticker"]))}
            for s in daily.scan["setups"]
        ]
        replay = service.replay(6)
        quotes = service.live.quotes if service.live else {}
        return {
            "status": status(),
            "market": market,
            "scan": {**daily.scan, "setups": setups},
            "replay": replay_summary(replay.trades) if replay else [],
            "breakouts": breakouts_now(daily.snapshots, quotes)["crossing"][:6],
        }

    @app.get("/api/live")
    def live():
        daily = require_daily()
        quotes = service.live.quotes if service.live else {}
        return {"status": status(), **breakouts_now(daily.snapshots, quotes)}

    @app.get("/api/screener")
    def screener_data():
        daily = require_daily()
        setups = {s["ticker"]: s for s in daily.scan["setups"]}
        rows = []
        for ticker, snap in daily.snapshots.items():
            setup = setups.get(ticker)
            fundamentals = service.fundamentals.get(ticker, {})
            rows.append(
                {
                    "ticker": ticker,
                    "symbol": symbol(ticker),
                    **snap,
                    "setup": setup["kind"] if setup else None,
                    "name": fundamentals.get("name"),
                    "sector": fundamentals.get("sector"),
                    "pe": fundamentals.get("pe"),
                    "market_cap": fundamentals.get("market_cap"),
                    "live": live_row(snap, service.quote(ticker)),
                }
            )
        return {"status": status(), "rows": clean(rows)}

    @app.get("/api/stock/{name:path}")
    def stock_data(name: str):
        daily = require_daily()
        ticker = service.resolve(name)
        if ticker is None:
            raise HTTPException(404, f"{name} is not in the Nifty 50 or Nifty Midcap 150 lists.")
        snap = daily.snapshots[ticker]
        setup = next((s for s in daily.scan["setups"] if s["ticker"] == ticker), None)
        replay = service.replay(12)
        trades = replay.trades[replay.trades["ticker"] == ticker] if replay else None
        fundamentals = service.company(ticker)
        return clean(
            {
                "status": status(),
                "ticker": ticker,
                "symbol": symbol(ticker),
                "snapshot": snap,
                "live": live_row(snap, service.quote(ticker)),
                "setup": setup,
                "progress": setup_progress(setup, service.quote(ticker)) if setup else None,
                "chart": service.stock_chart(ticker),
                "benchmark": service.benchmark_chart(),
                "trades": trades_records(trades) if trades is not None else [],
                "fundamentals": fundamentals,
                "news": service.news(ticker),
            }
        )

    @app.get("/api/chart/{name:path}")
    def chart_data(name: str, days: int = Query(90, ge=20, le=400)):
        require_daily()
        ticker = service.resolve(name)
        if ticker is None:
            raise HTTPException(404, f"{name} is not in the Nifty 50 or Nifty Midcap 150 lists.")
        chart = service.stock_chart(ticker)
        return {"candles": chart["candles"][-days:]}

    @app.get("/api/track-record")
    def track_data(months: int = Query(6)):
        if months not in REPLAY_MONTHS:
            raise HTTPException(400, f"months must be one of {REPLAY_MONTHS}")
        require_daily()
        replay = service.replay(months)
        return {
            "status": status(),
            "start": replay.start,
            "end": replay.end,
            "stocks": replay.stocks,
            "stake": STAKE,
            "settings": clean(replay.settings),
            "summary": replay_summary(replay.trades),
            "curve": replay_curve(replay.trades),
            "trades": trades_records(replay.trades),
        }

    @app.get("/api/long-term")
    def long_term_data():
        if service.long_term is None:
            error = service.errors.get("long_term")
            raise HTTPException(503, error or "The long-term screen is still being worked out.")
        return {"status": status(), **service.long_term}

    return app
