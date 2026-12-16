# TradingTips

An AI stock **research assistant** for beginner investors in the Indian stock market (NSE).
Every weekday after the market closes it sends swing setups to study from the Nifty 50 and
Nifty Midcap 150. On Fridays (set by `long_term_days` in the config) the email also has
long-term ideas: it

1. downloads prices and fundamentals for the Nifty 50,
2. runs a set of configurable screens,
3. asks an LLM to explain the shortlisted companies in plain language, with risks and a
   beginner "concept of the day",
4. sends the digest to you on Telegram (or email), and
5. records every idea in a paper-trading ledger so you can check whether the signals actually
   beat the Nifty 50 **before** risking real money.

> ⚠️ **NOT FINANCIAL ADVICE.** This is an educational tool. Its output is a list of ideas to
> research, not recommendations to buy or sell. Screens can be wrong, data can be stale or
> inaccurate, and you can lose money in the stock market. It does **not** connect to any broker
> and cannot place orders. The same disclaimer is hard-coded into every digest and report.

## Quick start

Requires Python 3.10+.

```bash
git clone https://github.com/MohitSaraff/TradingTips.git
cd TradingTips
python -m venv .venv && source .venv/bin/activate
pip install -e ".[anthropic,dev]"     # or ".[openai,dev]"

cp .env.example .env                  # then fill in your keys (see below)

tradingtips run --dry-run             # prints the digest; sends nothing, records nothing
```

A dry run works with no API keys at all: without an LLM key it prints a simpler template digest
built directly from the screen results.

## Commands

| Command | What it does |
| --- | --- |
| `tradingtips run --dry-run` | Fetch data, screen and print the digest. Nothing is sent or recorded. |
| `tradingtips run` | Full pipeline: send the digest and record the ideas in the ledger. |
| `tradingtips run --no-llm` | Use the offline template digest instead of calling an LLM. |
| `tradingtips brief` | Print the writing rules and today's candidates, for a digest written outside this program. |
| `tradingtips run --digest-file FILE` | Send the digest text in `FILE` instead of calling an LLM. |
| `tradingtips run --refresh` | Ignore the local cache and re-download market data. |
| `tradingtips report` | Paper-trading performance of every past idea versus the Nifty 50. |
| `tradingtips report --send` | Also send that report to your channels. |
| `tradingtips backtest --months 3` | Replay the screens over the past 1 to 36 months and compare the picks 5, 10 and 20 trading days later with the Nifty 50 and the average stock. P/E, revenue growth and debt use Yahoo's dated earnings and statements, so each past day only sees results announced by then. Add `--csv FILE` to save every pick. |
| `tradingtips swing` | Print today's swing setups for the Nifty 50 and Nifty Midcap 150: market trend, support, resistance, and a stop-loss and target at 3 times the risk. The same section is added to the daily digest. |
| `tradingtips serve` | Run the website (install with `pip install -e ".[web]"`). See [Website](#website). |
| `tradingtips swing-backtest --months 6` | Replay those setups trade by trade: buy at the next open, exit at the stop-loss, the target or after 20 trading days (`--hold N` to change). Shows each trade's profit or loss on ₹10,000. Add `--csv FILE` to save every trade. |

## Configuration

### API keys (`.env`)

| Variable | Purpose |
| --- | --- |
| `LLM_PROVIDER` | `anthropic` (default), `openai`, or `none` for the offline template digest |
| `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` | Key for the chosen provider |
| `ANTHROPIC_MODEL` / `OPENAI_MODEL` | Optional model override |
| `NOTIFY_CHANNELS` | Comma-separated: `telegram`, `email`, `console` |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | Telegram delivery |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `EMAIL_FROM`, `EMAIL_TO` | Email delivery |

**Telegram setup**

1. In Telegram, message [@BotFather](https://t.me/BotFather), send `/newbot` and copy the token
   into `TELEGRAM_BOT_TOKEN`.
2. Send any message to your new bot.
3. Open `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates` in a browser and copy
   `message.chat.id` into `TELEGRAM_CHAT_ID`.

**Email setup (Gmail):** create an [App Password](https://myaccount.google.com/apppasswords),
use it as `SMTP_PASSWORD`, and set `NOTIFY_CHANNELS=email`. The default port 587 uses STARTTLS;
set `SMTP_PORT=465` if your network only allows TLS from the start of the connection.

The email is sent as formatted HTML with a plain-text copy: headings, a table of levels and a
small price chart for each swing setup (support, resistance, stop-loss and target drawn on it),
and a link to each stock's live chart on Yahoo Finance. `EMAIL_TO` takes several addresses
separated by commas. Telegram and the console get the plain text.

### Screens (`config/screeners.json`)

```json
{
  "universe": "nifty50",
  "tickers": [],
  "top_n": 5,
  "min_screens_passed": 2,
  "screeners": [
    {"name": "rsi_oversold", "params": {"threshold": 30, "window": 14}},
    {"name": "above_sma", "params": {"window": 200}},
    {"name": "pe_below_sector_median", "params": {}},
    {"name": "positive_revenue_growth", "params": {}},
    {"name": "low_debt", "params": {"max_debt_to_equity": 100}}
  ]
}
```

| Screener | Passes when | Parameters |
| --- | --- | --- |
| `rsi_oversold` | RSI is below the threshold (recently sold off hard) | `threshold`, `window` |
| `above_sma` | Price is above its N-day simple moving average (long-term uptrend) | `window` |
| `pe_below_sector_median` | P/E is below the median of same-sector stocks in the universe | `min_peers` |
| `positive_revenue_growth` | Year-over-year revenue growth is above the minimum | `min_growth` |
| `low_debt` | Debt-to-equity (in %, as Yahoo reports it) is below the ceiling | `max_debt_to_equity` |

- `universe`: `nifty50`, or `custom` to use only the symbols in `tickers`. With `nifty50`, any
  `tickers` are added on top. Use plain NSE symbols (`"INFY"`); `.NS` is added for you.
- `min_screens_passed`: how many screens a stock must pass to be shortlisted.
- `top_n`: maximum ideas per day, ranked by screens passed and then signal strength.
- `ledger_cooldown_days` (default 30): a stock already in the ledger is not recorded again
  within this many days, so one long-running signal is not counted as many paper trades.

### Swing setups (the `swing` block in `config/screeners.json`)

```json
"swing": {
  "enabled": true,
  "universes": ["nifty50", "midcap150"],
  "top_n": 5,
  "reward_to_risk": 3,
  "max_hold_days": 20
}
```

`long_term_days` (default `["Friday"]`) lists the weekdays whose email also has the long-term
ideas and records them in the ledger; on other days the email has only the swing setups.

The daily digest ends with a "swing setups to study" section. A setup is only shown when the
Nifty 50 is above its 50-day average and the stock is in an uptrend (close above the 50-day
average, which is above the 200-day average):

| Setup | Shown when |
| --- | --- |
| `breakout` | First close above the highest price of the previous 20 days, on more than 1.5 times the usual volume |
| `near_breakout` | Close within 2% below that resistance, with the last 10 days in a range under 6% |
| `pullback` | A dip to the 20-day average in the last 3 days, then a close above the previous day's high |

Each setup lists a stop-loss just below recent support and a target at `reward_to_risk` times
the distance to the stop. Setups whose stop is closer than `min_risk_pct` (1.5) or further than
`max_risk_pct` (8) of the price are left out. Set `"enabled": false` to remove the section.

In our replays most setups did not reach their target, so treat them as chart-reading practice
and check `tradingtips swing-backtest` before trusting them.

The built-in Nifty 50 and Nifty Midcap 150 lists are in `src/tradingtips/data/universe.py`. The index is rebalanced
twice a year, so review it occasionally.

## Scheduling without an LLM API key (Devin)

If you have no Anthropic or OpenAI key, a scheduled Devin session can write the digest. Each
weekday after the close it runs `tradingtips brief`, writes the digest from that brief into a
file, then runs `tradingtips run --digest-file FILE`, which sends it and records the ideas in
the ledger. On days without long-term ideas the brief says so, and `tradingtips run --no-llm`
sends the swing setups. It needs `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` saved as Devin secrets.

## Scheduling with GitHub Actions

`.github/workflows/daily-digest.yml` can run the pipeline Monday to Friday at 16:15 IST
(NSE closes at 15:30 IST) and commit the updated `ledger/suggestions.csv` back to the repo.
Its schedule is commented out by default; uncomment it once you have an LLM API key.

1. In the repo go to **Settings → Secrets and variables → Actions**.
2. Add **secrets**: `ANTHROPIC_API_KEY` (or `OPENAI_API_KEY`), `TELEGRAM_BOT_TOKEN`,
   `TELEGRAM_CHAT_ID` (and `SMTP_USER` / `SMTP_PASSWORD` for email).
3. Optionally add **variables**: `LLM_PROVIDER`, `NOTIFY_CHANNELS`, `ANTHROPIC_MODEL`,
   `OPENAI_MODEL`, `SMTP_HOST`, `SMTP_PORT`, `EMAIL_FROM`, `EMAIL_TO`.
4. Under **Settings → Actions → General → Workflow permissions**, allow "Read and write
   permissions" so the workflow can commit the ledger.
5. Test it from the **Actions** tab with **Run workflow** (tick "Dry run" for a safe first try).

The schedule does not know about NSE holidays; on a holiday the run simply repeats the previous
close, and the ledger cooldown prevents duplicate entries. GitHub may start scheduled runs a few
minutes late.

## Paper-trading ledger

Each real run appends the day's ideas to `ledger/suggestions.csv` with the date, closing price
and the Nifty 50 close on the same day. `tradingtips report` then treats every idea as a pretend
equal-sized purchase held until today and shows:

- the return of each idea, the Nifty 50 return over the same days, and the difference,
- the average return versus the average Nifty 50 return,
- the share of ideas in profit and the share that beat the Nifty 50.

Brokerage and taxes are ignored. Give it several months before drawing conclusions.

## Website

`tradingtips serve --host 0.0.0.0 --port 8000` runs a website on the same rules, with no LLM:

- **Dashboard:** Nifty trend and market filter, today's top swing setups with an annotated chart,
  the delayed live price and where it sits between stop-loss and target.
- **Breaking out:** stocks in an uptrend trading above their 20-day high during the session, with
  projected volume. Unconfirmed until the close.
- **Screener:** all 198 stocks filtered on index, setup, trend, RSI, distance from the 52-week
  high, volume, P/E and sector, with CSV export.
- **Stock page:** candlestick chart with averages, support, resistance, stop-loss, target and past
  signals; key numbers, headlines, a 12-month signal history and a position-size calculator.
- **Track record:** the 3, 6 or 12-month replay with every trade, results by setup and a running
  profit chart.
- **Long-term:** the weekly Nifty 50 screen, rebuilt after the configured long-term day's close.
- **Learn** and **About:** how the rules work, the glossary and the settings in use.

Daily prices refresh after each close, intraday quotes (5-minute bars from Yahoo, about 15
minutes delayed) every 90 seconds while NSE is open. Before making the site public, check the
data licence and the SEBI rules for research analysts.

Set `TRADINGTIPS_SITE_PASSWORD` to ask visitors for a password (the browser's sign-in box; any
user name works). `/api/health` stays open for uptime checks.

### Hosting on Render

`render.yaml` deploys the site on Render's free plan: in Render choose **New > Blueprint**, pick
this repository, and enter a value for `TRADINGTIPS_SITE_PASSWORD` (leave it empty for no
password). The site gets a `https://<name>.onrender.com` address, and a custom domain can be
added under the service's **Settings > Custom Domains**. On the free plan the site sleeps after
15 minutes without visits; the next visit takes about a minute to start and then reloads prices.

### Android app

`android/` is a native Kotlin / Jetpack Compose app with the same pages and design as the
website: dashboard, breaking out, screener with search, stock page (interactive candlestick chart
with averages, volume, levels, past signals and a Nifty comparison; key numbers, headlines and a
position-size calculator), track record, long-term, learn and about, in light and dark themes. It
reads the website's JSON APIs, so the app and the site always show the same numbers and the rules
live only in Python. It places no orders and has no broker connection.

```bash
cd android
./gradlew assembleDebug            # app/build/outputs/apk/debug/app-debug.apk
./gradlew testDebugUnitTest
./gradlew assembleDebug -PapiBaseUrl=http://10.0.2.2:8000   # use a local server from the emulator
```

It needs JDK 17 and the Android SDK (API 35). The default server is
`https://tradingtips.onrender.com`; when it is asleep the app shows a "waking up" message and
retries on its own. CI builds the debug APK on every pull request that touches `android/`. A Play
Store release needs a signing key (keep it out of the repo) and the Play finance-app declaration.

## Project layout

```
src/tradingtips/
  data/        prices, fundamentals and news from Yahoo Finance; SQLite cache (.cache/)
  screeners/   screener interface, built-in screens and the ranking engine
  agent/       LLM clients, prompts, offline digest and the "concept of the day" curriculum
  notify/      pluggable delivery channels: telegram, email, console
  ledger/      CSV paper-trading ledger and the benchmark report
  web/         the website: FastAPI app, data refresh service, templates and static files
android/                         native Android app (Kotlin, Jetpack Compose) on the website APIs
  pipeline.py  wires the steps together
  cli.py       the `tradingtips` command
config/screeners.json            screen configuration
.github/workflows/               daily schedule and tests
tests/                           pytest suite (no network access needed)
```

### Extending

- **New screener:** subclass `Screener` in `src/tradingtips/screeners/`, set `name`, implement
  `evaluate()` and decorate it with `@register`. Then add it to `config/screeners.json`.
- **New delivery channel:** subclass `Notifier` in `src/tradingtips/notify/`, decorate it with
  `@register`, import it in `notify/__init__.py` and add its name to `NOTIFY_CHANNELS`.

## Development

```bash
pip install -e ".[dev]"
pytest
ruff check src tests
```

## Limitations

- Data comes from Yahoo Finance via `yfinance`, an unofficial source that can be delayed,
  incomplete or wrong, and may rate-limit requests.
- Fundamentals are the latest snapshot only; the screens do not look at history or quality of
  earnings.
- LLM text can contain mistakes. The prompt forbids buy/sell calls and invented numbers, but
  always check facts against the company's own filings.
- No broker integration, no order placement, no portfolio tracking of real money - by design.
