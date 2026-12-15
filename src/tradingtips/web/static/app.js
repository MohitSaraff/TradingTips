/* Shared helpers for every page. */
const TT = (() => {
  const inr = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2, minimumFractionDigits: 2 });
  const inr0 = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
  const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

  const fmt = {
    price: (v) => (v == null ? "–" : "₹" + inr.format(v)),
    num: (v, d = 2) => (v == null ? "–" : Number(v).toFixed(d)),
    pct: (v, d = 1) => (v == null ? "–" : (v * 100).toFixed(d) + "%"),
    signed: (v, d = 1) => (v == null ? "–" : (v > 0 ? "+" : "") + (v * 100).toFixed(d) + "%"),
    rupees: (v) => (v == null ? "–" : (v > 0 ? "+" : v < 0 ? "−" : "") + "₹" + inr0.format(Math.abs(v))),
    x: (v) => (v == null ? "–" : Number(v).toFixed(1) + "×"),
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

  function chartOptions(el, extra = {}) {
    return {
      width: el.clientWidth,
      height: el.clientHeight,
      layout: { background: { color: "transparent" }, textColor: css("--text-muted"), fontFamily: css("--font") },
      grid: { vertLines: { color: css("--border") + "80" }, horzLines: { color: css("--border") + "80" } },
      rightPriceScale: { borderColor: css("--border") },
      timeScale: { borderColor: css("--border") },
      crosshair: { mode: 0 },
      localization: { priceFormatter: (p) => "₹" + inr.format(p) },
      ...extra,
    };
  }

  function makeChart(el, extra) {
    const chart = LightweightCharts.createChart(el, chartOptions(el, extra));
    new ResizeObserver(() => chart.applyOptions({ width: el.clientWidth, height: el.clientHeight })).observe(el);
    return chart;
  }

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

  // search + menu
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
    nav.classList.toggle("open");
    menu.setAttribute("aria-expanded", nav.classList.contains("open"));
  });
  if (!["dashboard", "breakouts", "screener", "stock", "track", "long_term"].includes(document.body.dataset.page)) {
    getJSON("/api/health").then(updateStatus).catch(() => {});
  }

  return { fmt, tone, esc, stockUrl, yahooUrl, tag, labels, getJSON, load, updateStatus, table, makeChart, priceLine, css, downloadCSV, sizer };
})();
