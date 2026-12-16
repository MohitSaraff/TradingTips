/* Shared helpers for every page. */
const TT = (() => {
  const inr = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2, minimumFractionDigits: 2 });
  const inr0 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
  const compact = new Intl.NumberFormat("en-IN", { notation: "compact", maximumFractionDigits: 2 });
  const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

  const fmt = {
    price: (v) => (v == null ? "–" : "₹" + inr.format(v)),
    num: (v, d = 2) => (v == null ? "–" : Number(v).toFixed(d)),
    pct: (v, d = 1) => (v == null ? "–" : (v * 100).toFixed(d) + "%"),
    signed: (v, d = 1) => (v == null ? "–" : (v > 0 ? "+" : "") + (v * 100).toFixed(d) + "%"),
    rupees: (v) => (v == null ? "–" : (v > 0 ? "+" : v < 0 ? "−" : "") + "₹" + inr0.format(Math.abs(v))),
    x: (v) => (v == null ? "–" : Number(v).toFixed(1) + "×"),
    compact: (v) => (v == null ? "–" : compact.format(v)),
    cap: (v) => {
      if (v == null) return "–";
      const cr = v / 1e7;
      return cr >= 1e5 ? "₹" + (cr / 1e5).toFixed(2) + "L Cr" : "₹" + inr0.format(cr) + " Cr";
    },
    date: (s) => {
      if (!s) return "–";
      const d = new Date(s + "T00:00:00");
      return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
    },
    dateShort: (s) => {
      if (!s) return "–";
      const d = new Date(s + "T00:00:00");
      return d.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
    },
  };
  const tone = (v) => (v == null ? "" : v > 0 ? "up" : v < 0 ? "down" : "");
  const esc = (s) =>
    String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  const stockUrl = (sym) => "/stock/" + encodeURIComponent(sym);
  const yahooUrl = (sym) => "https://finance.yahoo.com/quote/" + encodeURIComponent(sym + ".NS");
  const labels = { breakout: "Breakout", near_breakout: "Near breakout", pullback: "Pullback" };
  const tag = (kind) => (kind ? `<span class="tag ${kind}">${labels[kind] || kind}</span>` : "");

  async function getJSON(url) {
    const res = await fetch(url, { credentials: "same-origin" });
    if (!res.ok) {
      let detail = res.statusText;
      try { detail = (await res.json()).detail || detail; } catch (_) {}
      const err = new Error(detail);
      err.status = res.status;
      throw err;
    }
    return res.json();
  }

  /* Retry while the server is still downloading the first batch of prices. */
  async function load(url, el, render) {
    try {
      const data = await getJSON(url);
      updateStatus(data.status);
      render(data);
    } catch (err) {
      if (err.status === 503) {
        if (el) el.innerHTML = `<div class="skeleton">${esc(err.message)}</div>`;
        setTimeout(() => load(url, el, render), 5000);
      } else if (el) {
        el.innerHTML = `<div class="empty">${esc(err.message)}</div>`;
      }
    }
  }

  function updateStatus(s) {
    if (!s) return;
    const dot = document.getElementById("status-dot");
    const text = document.getElementById("status-text");
    dot.classList.toggle("open", !!s.market_open);
    const parts = [];
    parts.push(s.market_open ? "Market open" : "Market closed");
    if (s.live_session && s.live_session > (s.daily_date || "")) {
      parts.push(`live prices as of ${s.live_time} IST`);
    }
    if (s.daily_date) parts.push(`setups from the ${fmt.date(s.daily_date)} close`);
    text.textContent = parts.join(" · ");
  }

  /* Sortable, filterable table. columns: [{key, label, render, num, sort}] */
  function table(el, columns, rows, opts = {}) {
    let sortKey = opts.sortKey || null;
    let sortDir = opts.sortDir || -1;
    function value(row, col) {
      return col.sort ? col.sort(row) : row[col.key];
    }
    function draw() {
      const sorted = [...rows];
      if (sortKey) {
        const col = columns.find((c) => c.key === sortKey);
        sorted.sort((a, b) => {
          const x = value(a, col), y = value(b, col);
          if (x == null && y == null) return 0;
          if (x == null) return 1;
          if (y == null) return -1;
          return (x > y ? 1 : x < y ? -1 : 0) * sortDir;
        });
      }
      const head = columns
        .map((c) => {
          const sort = c.key === sortKey ? (sortDir > 0 ? "ascending" : "descending") : "none";
          return `<th class="sortable ${c.num ? "r" : ""}" data-key="${c.key}" aria-sort="${sort}" ${c.title ? `title="${esc(c.title)}"` : ""}>${c.label}</th>`;
        })
        .join("");
      const body = sorted.length
        ? sorted
            .slice(0, opts.limit || sorted.length)
            .map((r) => "<tr>" + columns.map((c) => `<td class="${c.num ? "r" : ""}">${c.render ? c.render(r) : esc(r[c.key] ?? "–")}</td>`).join("") + "</tr>")
            .join("")
        : `<tr><td colspan="${columns.length}" class="muted" style="text-align:center;padding:20px">${opts.empty || "Nothing to show."}</td></tr>`;
      el.innerHTML = `<div class="table-wrap${opts.tall ? " tall" : ""}"><table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`;
      el.querySelectorAll("th.sortable").forEach((th) =>
        th.addEventListener("click", () => {
          const key = th.dataset.key;
          if (sortKey === key) sortDir = -sortDir;
          else { sortKey = key; sortDir = columns.find((c) => c.key === key).num ? -1 : 1; }
          draw();
        })
      );
    }
    draw();
    return { update(newRows) { rows = newRows; draw(); } };
  }

  function themeOptions() {
    const border = css("--border"), label = css("--ink");
    return {
      layout: { background: { color: "transparent" }, textColor: css("--text-muted"), fontFamily: css("--mono"), fontSize: 11 },
      grid: { vertLines: { visible: false }, horzLines: { color: border + "90", style: 1 } },
      rightPriceScale: { borderColor: border },
      timeScale: { borderColor: border },
      crosshair: { vertLine: { labelBackgroundColor: label }, horzLine: { labelBackgroundColor: label } },
    };
  }

  function chartOptions(el, extra = {}) {
    const theme = themeOptions();
    return {
      width: el.clientWidth,
      height: el.clientHeight,
      ...theme,
      crosshair: { mode: 0, ...theme.crosshair },
      localization: { priceFormatter: (p) => "₹" + inr.format(p) },
      ...extra,
    };
  }

  const charts = [];
  function makeChart(el, extra) {
    const chart = LightweightCharts.createChart(el, chartOptions(el, extra));
    new ResizeObserver(() => chart.applyOptions({ width: el.clientWidth, height: el.clientHeight })).observe(el);
    charts.push(chart);
    return chart;
  }

  /* Chart times come back as "YYYY-MM-DD", a business-day object or a timestamp. */
  function timeKey(t) {
    if (t == null) return null;
    if (typeof t === "string") return t;
    const pad = (n) => String(n).padStart(2, "0");
    if (typeof t === "object") return `${t.year}-${pad(t.month)}-${pad(t.day)}`;
    return new Date(t * 1000).toISOString().slice(0, 10);
  }

  /* Wilder RSI computed the same way as the `ta` library used for Key numbers. */
  function rsiSeries(candles, n = 14) {
    const a = 1 / n;
    let gain = 0, loss = 0;
    return candles.map((k, i) => {
      const ch = i ? k.close - candles[i - 1].close : 0;
      gain = gain * (1 - a) + Math.max(ch, 0) * a;
      loss = loss * (1 - a) + Math.max(-ch, 0) * a;
      if (i < n - 1) return { time: k.time };
      return { time: k.time, value: loss === 0 ? 100 : 100 - 100 / (1 + gain / loss) };
    });
  }

  const AVERAGES = [["sma20", "20-day avg", "#3b82f6"], ["sma50", "50-day avg", "#f59e0b"], ["sma200", "200-day avg", "#a855f7"]];

  /* Full stock chart: ranges, chart types, indicator toggles, hover legend, click-to-measure, RSI, Nifty comparison. */
  function stockChart(root, d) {
    const c = d.chart.candles;
    if (!c.length) { root.innerHTML = `<div class="empty">No price history.</div>`; return; }
    const byTime = new Map(c.map((k, i) => [k.time, i]));
    const volAt = new Map(d.chart.volume.map((v) => [v.time, v.value]));
    const avgAt = Object.fromEntries(AVERAGES.map(([k]) => [k, new Map(d.chart[k].map((p) => [p.time, p.value]))]));
    const bench = (d.benchmark || []).filter((p) => byTime.has(p.time));
    const benchAt = new Map(bench.map((p) => [p.time, p.value]));
    const rsiData = rsiSeries(c);
    const rsiAt = new Map(rsiData.filter((p) => p.value != null).map((p) => [p.time, p.value]));
    const narrow = root.clientWidth < 600;
    const axisWidth = narrow ? 64 : 84;
    const state = { type: "candles", range: narrow ? 66 : 130, sma20: true, sma50: true, sma200: false, volume: true, levels: true, signals: true, rsi: false, compare: false, anchor: null };
    const toggles = [
      ...AVERAGES,
      ["volume", "Volume"], ["levels", "Levels"], ["signals", "Past signals"], ["rsi", "RSI"],
      ...(bench.length ? [["compare", "vs Nifty 50", css("--text-muted")]] : []),
    ];
    const ranges = [["1M", 22], ["3M", 66], ["6M", 130], ["1Y", 260], ["2Y", 520]];
    root.classList.add("chart-card");
    root.innerHTML = `
      <div class="chart-toolbar">
        <div class="seg" data-group="range">${ranges.map(([l, n]) => `<button data-range="${n}" aria-pressed="${n === state.range}">${l}</button>`).join("")}</div>
        <div class="seg" data-group="type">${[["candles", "Candles"], ["line", "Line"], ["area", "Area"]].map(([k, l]) => `<button data-type="${k}" aria-pressed="${k === state.type}">${l}</button>`).join("")}</div>
        <span class="spacer"></span>
        <button class="icon-btn" data-act="fit" title="Show all history" aria-label="Show all history"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12h18M7 8l-4 4 4 4M17 8l4 4-4 4"/></svg></button>
        <button class="icon-btn" data-act="fullscreen" title="Full screen" aria-label="Full screen"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M8 3H5a2 2 0 0 0-2 2v3M21 8V5a2 2 0 0 0-2-2h-3M3 16v3a2 2 0 0 0 2 2h3M16 21h3a2 2 0 0 0 2-2v-3"/></svg></button>
      </div>
      <div class="chips" style="margin-bottom:10px">${toggles.map(([k, l, color]) => `<button class="chip" data-toggle="${k}" aria-pressed="${state[k]}">${color ? `<i style="background:${color}"></i>` : ""}${l}</button>`).join("")}</div>
      <div class="chart-shell">
        <div class="chart-legend" data-legend></div>
        <div class="chart-big" data-main></div>
        <div class="chart-rsi" data-rsi hidden></div>
      </div>
      <p class="small muted chart-hint">Move across the chart to read each day. Click a day to measure the move from it, click again to clear. Scroll or pinch to zoom, drag to pan. Dashed lines are support and resistance; arrows are past signals.</p>`;
    const mainEl = root.querySelector("[data-main]"), rsiEl = root.querySelector("[data-rsi]"), legend = root.querySelector("[data-legend]");
    const up = css("--up"), down = css("--down");
    let accent = css("--chart");
    const chart = makeChart(mainEl, { timeScale: { borderColor: css("--border"), minBarSpacing: 0.1 }, rightPriceScale: { borderColor: css("--border"), minimumWidth: axisWidth, scaleMargins: { top: 0.12, bottom: 0.2 } } });

    const vol = chart.addHistogramSeries({ priceScaleId: "vol", priceFormat: { type: "volume" }, lastValueVisible: false, priceLineVisible: false });
    chart.priceScale("vol").applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
    vol.setData(d.chart.volume.map((v) => ({ time: v.time, value: v.value, color: (v.up ? up : down) + "55" })));
    const avgs = {};
    for (const [k, , color] of AVERAGES) {
      avgs[k] = chart.addLineSeries({ color, lineWidth: 1.5, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false });
      avgs[k].setData(d.chart[k]);
    }
    const nifty = bench.length ? chart.addLineSeries({ color: css("--text-muted"), lineWidth: 1.5, priceLineVisible: false, lastValueVisible: true, visible: false, title: "Nifty 50" }) : null;
    if (nifty) nifty.setData(bench);

    const markers = [];
    for (const t of d.trades || []) {
      markers.push({ time: t.entry_date, position: "belowBar", color: accent, shape: "arrowUp", text: narrow ? "" : labels[t.setup] });
      if (t.outcome !== "open") markers.push({ time: t.exit_date, position: "aboveBar", color: t.return > 0 ? up : down, shape: "arrowDown", text: narrow ? "" : fmt.signed(t.return) });
    }
    markers.sort((a, b) => (a.time < b.time ? -1 : 1));
    document.addEventListener("tt-theme", () => {
      accent = css("--chart");
      for (const m of markers) if (m.shape === "arrowUp") m.color = accent;
      buildMain();
    });

    let main = null, lines = [];
    const autoscaleInfoProvider = (base) => {
      const r = base();
      if (r && d.setup && state.levels && !state.compare) {
        r.priceRange.minValue = Math.min(r.priceRange.minValue, d.setup.stop);
        r.priceRange.maxValue = Math.max(r.priceRange.maxValue, d.setup.target);
      }
      return r;
    };
    function buildMain() {
      if (main) chart.removeSeries(main);
      if (state.type === "candles") {
        main = chart.addCandlestickSeries({ upColor: up, downColor: down, borderVisible: false, wickUpColor: up, wickDownColor: down, autoscaleInfoProvider });
        main.setData(c);
      } else {
        const opts = { lineWidth: 2, priceLineVisible: false, autoscaleInfoProvider };
        main = state.type === "line"
          ? chart.addLineSeries({ ...opts, color: accent })
          : chart.addAreaSeries({ ...opts, lineColor: accent, topColor: accent + "50", bottomColor: accent + "04" });
        main.setData(c.map((k) => ({ time: k.time, value: k.close })));
      }
      lines = [];
      overlays();
    }
    function overlays() {
      for (const l of lines) main.removePriceLine(l);
      lines = [];
      const add = (price, title, color, style = 2) => {
        if (price != null) lines.push(main.createPriceLine({ price, color, lineWidth: 1, lineStyle: style, axisLabelVisible: true, title }));
      };
      if (state.levels && !state.compare) {
        add(d.snapshot.next_resistance, "Resistance", css("--text-muted"));
        add(d.snapshot.support, "Support", css("--text-muted"));
        if (d.setup) { add(d.setup.stop, "Stop-loss", down, 0); add(d.setup.target, "Target", up, 0); }
      }
      if (d.live && d.live.live) add(d.live.price, "Live " + d.live.time, accent, 1);
      if (state.anchor) add(state.anchor.close, "Measure from", css("--warn"), 3);
      main.setMarkers(state.signals ? markers : []);
      vol.applyOptions({ visible: state.volume });
      for (const [k] of AVERAGES) avgs[k].applyOptions({ visible: state[k] && !state.compare });
      if (nifty) nifty.applyOptions({ visible: state.compare });
      chart.priceScale("right").applyOptions({ mode: state.compare ? 2 : 0 });
      rsiEl.hidden = !state.rsi;
      if (state.rsi) ensureRsi();
    }

    let rsiChart = null, rsiLine = null;
    function ensureRsi() {
      if (rsiChart) return;
      rsiChart = makeChart(rsiEl, {
        handleScroll: false, handleScale: false,
        timeScale: { visible: false },
        rightPriceScale: { borderColor: css("--border"), minimumWidth: axisWidth, scaleMargins: { top: 0.12, bottom: 0.08 } },
        localization: { priceFormatter: (p) => p.toFixed(0) },
      });
      rsiLine = rsiChart.addLineSeries({ color: css("--violet"), lineWidth: 1.5, priceLineVisible: false });
      rsiLine.setData(rsiData);
      rsiLine.createPriceLine({ price: 70, color: down, lineWidth: 1, lineStyle: 2, title: "70" });
      rsiLine.createPriceLine({ price: 30, color: up, lineWidth: 1, lineStyle: 2, title: "30" });
      requestAnimationFrame(syncRsi);
    }
    function syncRsi() {
      if (!rsiChart) return;
      const r = chart.timeScale().getVisibleLogicalRange();
      if (r) rsiChart.timeScale().setVisibleLogicalRange(r);
      const width = chart.priceScale("right").width();
      if (width && rsiChart.priceScale("right").width() !== width) rsiChart.priceScale("right").applyOptions({ minimumWidth: width });
    }
    chart.timeScale().subscribeVisibleLogicalRangeChange(syncRsi);
    chart.timeScale().subscribeSizeChange(syncRsi);

    const n2 = (v) => (v == null ? "–" : inr.format(v));
    let shown = c[c.length - 1].time;
    function showLegend(time) {
      shown = byTime.has(time) ? time : c[c.length - 1].time;
      const i = byTime.get(shown), k = c[i], prev = c[i - 1];
      const chg = prev ? k.close / prev.close - 1 : null;
      const parts = [
        `<span class="lg-date">${fmt.date(k.time)}</span>`,
        `<span>O <b>${n2(k.open)}</b></span><span>H <b>${n2(k.high)}</b></span><span>L <b>${n2(k.low)}</b></span><span>C <b>${n2(k.close)}</b></span>`,
        `<span class="${tone(chg)}">${fmt.signed(chg, 2)}</span>`,
      ];
      if (state.volume) parts.push(`<span>Vol <b>${fmt.compact(volAt.get(k.time))}</b></span>`);
      if (!state.compare) for (const [key, label, color] of AVERAGES) if (state[key] && avgAt[key].get(k.time) != null) parts.push(`<span><i style="background:${color}"></i>${label.split(" ")[0]} <b>${n2(avgAt[key].get(k.time))}</b></span>`);
      if (state.rsi) parts.push(`<span>RSI <b>${fmt.num(rsiAt.get(k.time), 0)}</b></span>`);
      if (state.compare) {
        const r = chart.timeScale().getVisibleLogicalRange();
        const first = c[Math.min(c.length - 1, Math.max(0, Math.floor(r ? r.from : 0)))];
        const stockMove = k.close / first.close - 1;
        const niftyFirst = benchAt.get(first.time), niftyNow = benchAt.get(k.time);
        const niftyMove = niftyFirst && niftyNow ? niftyNow / niftyFirst - 1 : null;
        parts.push(`<span>Since ${fmt.dateShort(first.time)}: stock <b class="${tone(stockMove)}">${fmt.signed(stockMove)}</b> · Nifty <b class="${tone(niftyMove)}">${fmt.signed(niftyMove)}</b></span>`);
      }
      if (state.anchor) {
        const a = state.anchor, move = k.close / a.close - 1, days = i - a.index;
        parts.push(`<span class="lg-measure">${days >= 0 ? "From" : "Back to"} ${fmt.dateShort(a.time)}: <b class="${tone(days >= 0 ? move : -move)}">${fmt.signed(days >= 0 ? move : a.close / k.close - 1, 2)}</b> in ${Math.abs(days)} trading days</span>`);
      }
      legend.innerHTML = parts.join("");
    }
    chart.subscribeCrosshairMove((p) => {
      const t = timeKey(p.time);
      showLegend(t);
      if (rsiChart && rsiLine && rsiChart.setCrosshairPosition) {
        if (t && rsiAt.has(t)) rsiChart.setCrosshairPosition(rsiAt.get(t), t, rsiLine);
        else rsiChart.clearCrosshairPosition();
      }
    });
    chart.subscribeClick((p) => {
      const t = timeKey(p.time);
      if (!t || !byTime.has(t)) return;
      state.anchor = state.anchor ? null : { time: t, index: byTime.get(t), close: c[byTime.get(t)].close };
      overlays();
      showLegend(t);
    });

    function setRange(n) {
      state.range = n;
      chart.timeScale().setVisibleLogicalRange({ from: Math.max(0, c.length - n) - 0.5, to: c.length + 2 });
      root.querySelectorAll("[data-range]").forEach((b) => b.setAttribute("aria-pressed", String(+b.dataset.range === n)));
    }
    root.addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (!b || !root.contains(b)) return;
      if (b.dataset.range) setRange(+b.dataset.range);
      else if (b.dataset.type) {
        state.type = b.dataset.type;
        root.querySelectorAll("[data-type]").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
        const r = chart.timeScale().getVisibleLogicalRange();
        buildMain();
        if (r) chart.timeScale().setVisibleLogicalRange(r);
      } else if (b.dataset.toggle) {
        const k = b.dataset.toggle;
        state[k] = !state[k];
        b.setAttribute("aria-pressed", String(state[k]));
        overlays();
        showLegend(shown);
      } else if (b.dataset.act === "fit") {
        chart.timeScale().fitContent();
        root.querySelectorAll("[data-range]").forEach((x) => x.setAttribute("aria-pressed", "false"));
      } else if (b.dataset.act === "fullscreen") {
        if (document.fullscreenElement) document.exitFullscreen();
        else if (root.requestFullscreen) root.requestFullscreen();
      }
    });

    buildMain();
    setRange(state.range);
    showLegend(shown);
    return { chart, setRange };
  }

  /* Small area chart with a hover readout; clicking opens the stock page. */
  function sparkChart(el, points, opts = {}) {
    const change = points.length > 1 ? points[points.length - 1].value / points[0].value - 1 : 0;
    const color = opts.color || (change >= 0 ? css("--up") : css("--down"));
    const chart = makeChart(el, {
      handleScroll: false, handleScale: false,
      timeScale: { visible: false, borderVisible: false },
      rightPriceScale: { visible: true, borderVisible: false },
      grid: { vertLines: { visible: false }, horzLines: { color: css("--border") + "60" } },
      crosshair: { mode: 1, horzLine: { visible: false, labelVisible: false }, vertLine: { labelVisible: false, color: css("--text-muted"), style: 3 } },
    });
    const series = chart.addAreaSeries({ lineColor: color, topColor: color + "45", bottomColor: color + "00", lineWidth: 2, priceLineVisible: false, lastValueVisible: false, autoscaleInfoProvider: opts.autoscale });
    series.setData(points);
    const tip = document.createElement("div");
    tip.className = "spark-tip";
    const idle = `${opts.label || ""}<span class="${tone(change)}">${fmt.signed(change)}</span>`;
    tip.innerHTML = idle;
    el.appendChild(tip);
    chart.subscribeCrosshairMove((p) => {
      const v = p.time && p.seriesData.get(series);
      tip.innerHTML = v ? `${fmt.dateShort(timeKey(p.time))} · ${fmt.price(v.value)}` : idle;
    });
    if (opts.href) chart.subscribeClick(() => { location.href = opts.href; });
    chart.timeScale().fitContent();
    return { chart, series };
  }

  /* Briefly highlight an element when its value moves. */
  function flash(el, before, after) {
    if (!el || before == null || after == null || before === after) return;
    el.classList.remove("flash-up", "flash-down");
    void el.offsetWidth;
    el.classList.add(after > before ? "flash-up" : "flash-down");
  }

  function applyTheme(theme) {
    if (theme) document.documentElement.dataset.theme = theme;
    else delete document.documentElement.dataset.theme;
    try { theme ? localStorage.setItem("tt-theme", theme) : localStorage.removeItem("tt-theme"); } catch (_) {}
    const options = themeOptions();
    for (const chart of charts) chart.applyOptions(options);
    document.dispatchEvent(new Event("tt-theme"));
  }
  const darkNow = () => document.documentElement.dataset.theme
    ? document.documentElement.dataset.theme === "dark"
    : matchMedia("(prefers-color-scheme: dark)").matches;

  function priceLine(series, price, title, color, style = 2) {
    if (price == null) return;
    series.createPriceLine({ price, color, lineWidth: 1, lineStyle: style, axisLabelVisible: true, title });
  }

  function downloadCSV(name, columns, rows) {
    const escCell = (v) => {
      const s = v == null ? "" : String(v);
      return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
    };
    const lines = [columns.join(","), ...rows.map((r) => columns.map((c) => escCell(r[c])).join(","))];
    const blob = new Blob([lines.join("\n")], { type: "text/csv" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = name;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  /* Position-size calculator shared by Learn and the stock page. */
  function sizer(el, defaults = {}) {
    el.innerHTML = `
      <div class="filters">
        <label class="field">Capital (₹)<input type="number" data-k="capital" value="${defaults.capital || 100000}" min="0"></label>
        <label class="field">Risk per trade (%)<input type="number" data-k="risk" value="${defaults.risk || 1}" step="0.1" min="0"></label>
        <label class="field">Entry (₹)<input type="number" data-k="entry" value="${defaults.entry ?? ""}" step="0.05"></label>
        <label class="field">Stop-loss (₹)<input type="number" data-k="stop" value="${defaults.stop ?? ""}" step="0.05"></label>
        <label class="field">Reward : risk<input type="number" data-k="rr" value="${defaults.rr || 3}" step="0.5" min="0"></label>
      </div>
      <div class="kv" data-out></div>`;
    const out = el.querySelector("[data-out]");
    const get = (k) => parseFloat(el.querySelector(`[data-k="${k}"]`).value);
    function calc() {
      const capital = get("capital"), risk = get("risk") / 100, entry = get("entry"), stop = get("stop"), rr = get("rr");
      if (!(entry > 0) || !(stop > 0) || stop >= entry || !(capital > 0) || !(risk > 0)) {
        out.innerHTML = `<dt>Result</dt><dd class="muted">Enter an entry above the stop-loss.</dd>`;
        return;
      }
      const perShare = entry - stop;
      const budget = capital * risk;
      const shares = Math.floor(Math.min(budget / perShare, capital / entry));
      const target = entry + rr * perShare;
      out.innerHTML = `
        <dt>Most you would lose if the stop-loss is hit</dt><dd>${fmt.rupees(-shares * perShare)}</dd>
        <dt>Shares</dt><dd>${shares.toLocaleString("en-IN")}</dd>
        <dt>Money used</dt><dd>${fmt.price(shares * entry)} (${fmt.pct((shares * entry) / capital)} of capital)</dd>
        <dt>Target at ${rr}:1</dt><dd>${fmt.price(target)} (${fmt.signed(target / entry - 1)})</dd>
        <dt>Gain if the target is hit</dt><dd class="up">${fmt.rupees(shares * (target - entry))}</dd>
        <dt>Wins needed to break even</dt><dd>1 in ${fmt.num(1 + rr, 0)} trades (${fmt.pct(1 / (1 + rr), 0)}), before costs</dd>`;
    }
    el.querySelectorAll("input").forEach((i) => i.addEventListener("input", calc));
    calc();
  }

  /* Scrolling strip of delayed prices: the Nifty 50 and today's setups. */
  function ticker(d) {
    const el = document.getElementById("ticker");
    if (!el || !d || !d.scan) return;
    const m = d.market, st = d.status || {};
    const live = st.live_session && st.live_session > (st.daily_date || "");
    const items = [`<span class="tick tick-label">${live ? `Delayed · ${esc(st.live_time)} IST` : `Close · ${fmt.dateShort(st.daily_date)}`}</span>`];
    if (m && m.available) {
      const v = m.live ? m.live.price : m.close, ch = m.live ? m.live.change : m.change;
      items.push(`<span class="tick"><b>NIFTY 50</b> ${fmt.num(v, 2)} <span class="${tone(ch)}">${fmt.signed(ch, 2)}</span></span>`);
    }
    for (const s of d.scan.setups.slice(0, 30)) {
      const p = s.progress || {};
      items.push(`<a class="tick" href="${stockUrl(s.symbol)}"><i class="k ${s.kind}"></i><b>${esc(s.symbol)}</b> ${fmt.price(p.live ? p.price : s.close)}${p.live ? ` <span class="${tone(p.change)}">${fmt.signed(p.change)}</span>` : ""}</a>`);
    }
    if (items.length < 2) { el.innerHTML = ""; return; }
    const run = items.join("");
    const old = el.firstElementChild && el.firstElementChild.getAnimations ? el.firstElementChild.getAnimations()[0] : null;
    const at = old ? old.currentTime : null;
    el.innerHTML = `<div class="ticker-track" style="--dur:${Math.max(30, items.length * 4)}s">${run}${run.replace(/<a /g, '<a tabindex="-1" aria-hidden="true" ')}</div>`;
    const anim = at != null && el.firstElementChild.getAnimations ? el.firstElementChild.getAnimations()[0] : null;
    if (anim) anim.currentTime = at;
  }

  /* Fade sections in as they scroll into view. */
  const revealer = "IntersectionObserver" in window ? new IntersectionObserver((entries) => {
    for (const e of entries) if (e.isIntersecting) { e.target.classList.add("in"); revealer.unobserve(e.target); }
  }, { rootMargin: "0px 0px -6% 0px" }) : null;
  function reveal(root = document) {
    root.querySelectorAll(".reveal:not(.in)").forEach((el, i) => {
      if (!revealer) return el.classList.add("in");
      el.style.transitionDelay = Math.min(i, 6) * 70 + "ms";
      revealer.observe(el);
    });
  }
  document.querySelectorAll("main > *").forEach((el) => el.classList.add("reveal"));
  reveal();

  document.addEventListener("pointermove", (e) => {
    const c = e.target.closest && e.target.closest(".spot");
    if (!c) return;
    const r = c.getBoundingClientRect();
    c.style.setProperty("--mx", e.clientX - r.left + "px");
    c.style.setProperty("--my", e.clientY - r.top + "px");
  }, { passive: true });

  // theme, search, menu, back to top
  const themeBtn = document.getElementById("theme");
  const themeIcon = () => { themeBtn.textContent = darkNow() ? "☀" : "☾"; themeBtn.title = darkNow() ? "Light mode" : "Dark mode"; };
  themeBtn.addEventListener("click", () => { applyTheme(darkNow() ? "light" : "dark"); themeIcon(); });
  themeIcon();
  document.addEventListener("keydown", (e) => {
    if (e.key === "/" && !/^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement.tagName)) {
      e.preventDefault();
      document.getElementById("search").focus();
    }
  });
  const backTop = document.getElementById("back-top");
  addEventListener("scroll", () => backTop.classList.toggle("show", scrollY > 600), { passive: true });
  backTop.addEventListener("click", () => scrollTo({ top: 0 }));
  document.getElementById("search-form").addEventListener("submit", () => {
    const v = document.getElementById("search").value.trim().toUpperCase();
    if (v) location.href = stockUrl(v);
  });
  document.getElementById("search").addEventListener("change", (e) => {
    const v = e.target.value.trim().toUpperCase();
    const known = [...document.querySelectorAll("#symbols option")].some((o) => o.value === v);
    if (known) location.href = stockUrl(v);
  });
  const menu = document.getElementById("menu");
  menu.addEventListener("click", () => {
    const nav = document.getElementById("nav");
    const open = nav.classList.toggle("open");
    menu.setAttribute("aria-expanded", open);
    menu.textContent = open ? "✕" : "☰";
    document.body.style.overflow = open ? "hidden" : "";
  });
  if (document.body.dataset.page !== "dashboard") {
    const tick = () => getJSON("/api/overview").then(ticker).catch(() => {});
    tick();
    setInterval(tick, 60000);
  }
  if (!["dashboard", "breakouts", "screener", "stock", "track", "long_term"].includes(document.body.dataset.page)) {
    getJSON("/api/health").then(updateStatus).catch(() => {});
  }

  return { ticker, reveal, fmt, tone, esc, stockUrl, yahooUrl, tag, labels, getJSON, load, updateStatus, table, makeChart, priceLine, css, downloadCSV, sizer, stockChart, sparkChart, flash, timeKey, rsiSeries };
})();
