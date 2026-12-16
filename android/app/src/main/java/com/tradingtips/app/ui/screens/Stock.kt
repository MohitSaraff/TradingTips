package com.tradingtips.app.ui.screens

import java.text.DecimalFormatSymbols
import java.util.Locale
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.tradingtips.app.data.Api
import com.tradingtips.app.data.Fmt
import com.tradingtips.app.data.Stock
import com.tradingtips.app.data.Trade
import com.tradingtips.app.data.positionSize
import com.tradingtips.app.data.rememberLoader
import com.tradingtips.app.ui.components.Bullet
import com.tradingtips.app.ui.components.Change
import com.tradingtips.app.ui.components.Eyebrow
import com.tradingtips.app.ui.components.KvRow
import com.tradingtips.app.ui.components.Level
import com.tradingtips.app.ui.components.LoadBox
import com.tradingtips.app.ui.components.MonoText
import com.tradingtips.app.ui.components.Panel
import com.tradingtips.app.ui.components.SectionHead
import com.tradingtips.app.ui.components.Stat
import com.tradingtips.app.ui.components.StatGrid
import com.tradingtips.app.ui.components.StatusPill
import com.tradingtips.app.ui.components.StockChart
import com.tradingtips.app.ui.components.Tag
import com.tradingtips.app.ui.components.toneColor
import com.tradingtips.app.ui.components.universeLabel
import com.tradingtips.app.ui.theme.TT

@Composable
fun StockScreen(symbol: String) {
    val loader = rememberLoader(symbol, auto = { s: Stock -> s.status.marketOpen }) { Api.stock(symbol) }
    LoadBox(loader) { s -> StockPage(s) }
}

@Composable
private fun StockPage(s: Stock) {
    val c = TT.colors
    val uri = LocalUriHandler.current
    val snap = s.snapshot
    val live = s.live.takeIf { it.live }
    val setup = s.setup
    val f = s.fundamentals
    LazyColumn(contentPadding = ScreenPadding) {
        item {
            Eyebrow(listOfNotNull(universeLabel(snap.universe), f.sector).joinToString(" · "), Modifier.padding(top = 12.dp))
            Spacer(Modifier.height(10.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(s.symbol, style = MaterialTheme.typography.displayMedium, color = c.text, modifier = Modifier.weight(1f))
                if (setup != null) Tag(setup.label, kind = setup.kind)
            }
            if (f.name != null) Text(f.name, style = MaterialTheme.typography.bodyLarge, color = c.muted)
            Spacer(Modifier.height(14.dp))
            Row(verticalAlignment = Alignment.Bottom) {
                MonoText(Fmt.money(live?.price ?: snap.close), size = 30, weight = FontWeight.Bold)
                Spacer(Modifier.width(10.dp))
                Change(live?.change ?: snap.change, size = 15, modifier = Modifier.padding(bottom = 4.dp))
            }
            Spacer(Modifier.height(6.dp))
            Text(
                if (live != null) "Delayed price at ${Fmt.time(live.time)} IST, against the ${Fmt.shortDate(snap.date)} close of ${Fmt.money(live.prevClose)}"
                else "Close on ${Fmt.date(snap.date)}",
                style = MaterialTheme.typography.bodySmall,
                color = c.muted,
            )
            if (live != null) {
                Text(
                    "Day ${Fmt.money(live.dayLow, 1)} – ${Fmt.money(live.dayHigh, 1)} · volume pace ${Fmt.times(live.volumePace)}",
                    style = MaterialTheme.typography.labelSmall,
                    color = c.muted,
                )
            }
            Spacer(Modifier.height(10.dp))
            StatusPill(s.status)
        }

        if (setup != null) item {
            SectionHead("01", "The setup", trailing = Fmt.shortDate(setup.date).uppercase())
            Panel(ink = true) {
                Text("${s.symbol} ${setup.reason}.", style = MaterialTheme.typography.bodyLarge, color = c.inkFg)
                Spacer(Modifier.height(12.dp))
                Row {
                    InkStat("Close", Fmt.money(setup.close, 1), Modifier.weight(1f))
                    InkStat("Stop-loss", Fmt.money(setup.stop, 1), Modifier.weight(1f), Fmt.pct(-(setup.riskPct ?: 0.0)))
                    InkStat("Target", Fmt.money(setup.target, 1), Modifier.weight(1f), Fmt.pct(setup.rewardPct))
                }
                Spacer(Modifier.height(8.dp))
                Text(
                    "Reward to risk ${(setup.rewardToRisk ?: 3.0).toInt()} : 1 · ends after ${setup.maxHoldDays ?: 20} trading days if neither level is hit",
                    style = MaterialTheme.typography.bodySmall,
                    color = c.inkFg.copy(alpha = 0.7f),
                )
                val p = s.progress?.takeIf { it.live }
                if (p?.status == "above_resistance") {
                    Spacer(Modifier.height(10.dp)); Tag("Above resistance now, unconfirmed", kind = "breakout")
                }
                if (p?.position != null) {
                    Spacer(Modifier.height(12.dp))
                    ProgressBar(p.position)
                }
            }
        }

        item {
            SectionHead(if (setup != null) "02" else "01", "Chart")
            Panel(padding = 14.dp) {
                StockChart(
                    chart = s.chart,
                    benchmark = s.benchmark,
                    trades = s.trades,
                    levels = if (setup != null) listOf(
                        Level(setup.target, "TARGET", c.up),
                        Level(setup.stop, "STOP", c.down),
                    ) + listOfNotNull(snap.nextResistance?.let { Level(it, "RESISTANCE", c.muted) })
                    else listOfNotNull(
                        snap.nextResistance?.let { Level(it, "RESISTANCE", c.muted) },
                        snap.support?.let { Level(it, "SUPPORT", c.muted) },
                    ),
                    livePrice = live?.price,
                )
            }
        }

        item {
            SectionHead(if (setup != null) "03" else "02", "Key numbers")
            Panel(padding = 16.dp) {
                StatGrid(
                    listOf(
                        Triple("1 week", Fmt.pct(snap.change1w), toneColor(snap.change1w)),
                        Triple("1 month", Fmt.pct(snap.change1m), toneColor(snap.change1m)),
                        Triple("3 months", Fmt.pct(snap.change3m), toneColor(snap.change3m)),
                        Triple("1 year", Fmt.pct(snap.change1y), toneColor(snap.change1y)),
                        Triple("52-week high", Fmt.money(snap.high52w, 1), null),
                        Triple("52-week low", Fmt.money(snap.low52w, 1), null),
                        Triple("From 52w high", Fmt.pct(snap.fromHigh), toneColor(snap.fromHigh)),
                        Triple("RSI (14)", Fmt.num(snap.rsi, 1), null),
                        Triple("20-day avg", Fmt.money(snap.sma20, 1), null),
                        Triple("50-day avg", Fmt.money(snap.sma50, 1), null),
                        Triple("200-day avg", Fmt.money(snap.sma200, 1), null),
                        Triple("Trend", if (snap.uptrend) "Uptrend" else "No uptrend", if (snap.uptrend) c.up else c.muted),
                        Triple("Resistance", Fmt.money(snap.nextResistance, 1), null),
                        Triple("Support", Fmt.money(snap.support, 1), null),
                        Triple("Volume vs usual", Fmt.times(snap.volumeRatio), null),
                    ) + listOfNotNull(
                        f.pe?.let { Triple("P/E", Fmt.num(it, 1), null) },
                        f.marketCap?.let { Triple("Market cap", Fmt.crore(it), null) },
                        f.roe?.let { Triple("ROE", Fmt.pct(it, signed = false), null) },
                        f.debtToEquity?.let { Triple("Debt / equity", Fmt.num(it, 0) + "%", null) },
                        f.industry?.let { Triple("Industry", it, null) },
                    ),
                )
            }
        }

        item {
            SectionHead(if (setup != null) "04" else "03", "Position size")
            Panel(padding = 16.dp) {
                Sizer(entry = setup?.close ?: snap.close, stop = setup?.stop ?: snap.support, ratio = setup?.rewardToRisk)
            }
        }

        item {
            SectionHead(if (setup != null) "05" else "04", "Past signals", trailing = "12 MONTHS")
            if (s.trades.isEmpty()) {
                Text("The rules gave no signal on ${s.symbol} in the last 12 months.", style = MaterialTheme.typography.bodyMedium, color = c.muted)
            }
        }
        items(s.trades.reversed()) { TradeRow(it, showSymbol = false) }

        if (s.news.isNotEmpty()) item {
            SectionHead(if (setup != null) "06" else "05", "Headlines")
            s.news.forEach { Bullet(it) }
        }

        item {
            if (!f.summary.isNullOrBlank()) {
                SectionHead("—", "About the company")
                var expanded by rememberSaveable { mutableStateOf(false) }
                Text(
                    f.summary,
                    style = MaterialTheme.typography.bodyMedium,
                    color = c.muted,
                    maxLines = if (expanded) Int.MAX_VALUE else 4,
                )
                TextButton(onClick = { expanded = !expanded }) { Text(if (expanded) "Show less" else "Read more", color = c.accentText) }
            }
            Spacer(Modifier.height(12.dp))
            OutlinedButton(onClick = { uri.openUri("https://finance.yahoo.com/quote/${s.ticker}") }, modifier = Modifier.fillMaxWidth()) {
                Text("Open ${s.symbol} on Yahoo Finance ↗", color = c.text)
            }
        }
        footer()
    }
}

@Composable
private fun InkStat(label: String, value: String, modifier: Modifier, note: String? = null) {
    val c = TT.colors
    Column(modifier) {
        Text(label.uppercase(), style = MaterialTheme.typography.labelSmall, color = c.inkFg.copy(alpha = 0.6f))
        MonoText(value, size = 15, color = c.inkFg, weight = FontWeight.Bold)
        if (note != null) MonoText(note, size = 11, color = c.accent)
    }
}

@Composable
fun TradeRow(t: Trade, showSymbol: Boolean, onClick: (() -> Unit)? = null) {
    val c = TT.colors
    val (outcome, kind) = when (t.outcome) {
        "target" -> "Hit target" to "up"
        "stop" -> "Hit stop" to "down"
        "time" -> "Time up" to null
        "open" -> "Still open" to "warn"
        else -> t.outcome to null
    }
    Panel(Modifier.padding(bottom = 8.dp), padding = 14.dp, onClick = onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(if (showSymbol) t.symbol else t.label, style = MaterialTheme.typography.titleMedium, color = c.text)
                Text(
                    (if (showSymbol) "${t.label} · " else "") + "${Fmt.shortDate(t.entryDate)} → ${t.exitDate?.let { Fmt.shortDate(it) } ?: "now"}" +
                        (t.daysHeld?.let { " · $it days" } ?: ""),
                    style = MaterialTheme.typography.labelSmall,
                    color = c.muted,
                )
            }
            Column(horizontalAlignment = Alignment.End) {
                Tag(outcome, kind = kind)
                Spacer(Modifier.height(4.dp))
                MonoText("${Fmt.pct(t.ret)} · ${Fmt.signedMoney(t.rupees)}", size = 12, color = toneColor(t.ret), weight = FontWeight.Bold)
            }
        }
        Spacer(Modifier.height(6.dp))
        Text(
            "Entry ${Fmt.money(t.entry, 1)} · Stop ${Fmt.money(t.stop, 1)} · Target ${Fmt.money(t.target, 1)}" +
                (t.exit?.let { " · Exit ${Fmt.money(it, 1)}" } ?: ""),
            style = MaterialTheme.typography.labelSmall,
            color = c.muted,
        )
    }
}

/** Same calculator as the website's: shares so that a stop-loss hit costs a fixed share of capital. */
@Composable
fun Sizer(entry: Double?, stop: Double?, ratio: Double? = null) {
    val c = TT.colors
    var capital by rememberSaveable { mutableStateOf("100000") }
    var risk by rememberSaveable { mutableStateOf("1") }
    var entryText by rememberSaveable(entry) { mutableStateOf(entry?.let { String.format(Locale.US, "%.2f", it) } ?: "") }
    var stopText by rememberSaveable(stop) { mutableStateOf(stop?.let { String.format(Locale.US, "%.2f", it) } ?: "") }
    var rr by rememberSaveable(ratio) { mutableStateOf(ratio?.let { String.format(Locale.US, "%.1f", it).removeSuffix(".0") } ?: "3") }
    Text(
        "Size every trade so that hitting the stop-loss costs a small, fixed share of your capital, often 1%.",
        style = MaterialTheme.typography.bodySmall,
        color = c.muted,
    )
    Spacer(Modifier.height(10.dp))
    Row {
        NumField("Capital (₹)", capital, { capital = it }, Modifier.weight(1f))
        Spacer(Modifier.width(8.dp))
        NumField("Risk per trade (%)", risk, { risk = it }, Modifier.weight(1f))
    }
    Row {
        NumField("Entry (₹)", entryText, { entryText = it }, Modifier.weight(1f))
        Spacer(Modifier.width(8.dp))
        NumField("Stop-loss (₹)", stopText, { stopText = it }, Modifier.weight(1f))
    }
    NumField("Reward : risk", rr, { rr = it }, Modifier.fillMaxWidth())
    Spacer(Modifier.height(8.dp))
    val cap = capital.toDoubleOrNull() ?: 0.0
    val ratio = rr.toDoubleOrNull() ?: 0.0
    val sizing = positionSize(cap, risk.toDoubleOrNull() ?: 0.0, entryText.toDoubleOrNull() ?: 0.0, stopText.toDoubleOrNull() ?: 0.0, ratio)
    if (sizing == null || ratio <= 0) {
        Text("Enter an entry above the stop-loss.", style = MaterialTheme.typography.bodyMedium, color = c.muted)
    } else {
        val e = entryText.toDouble()
        KvRow("Most you would lose if the stop-loss is hit", Fmt.signedMoney(-sizing.loss), c.down)
        KvRow("Shares", "%,d".format(sizing.shares))
        KvRow("Money used", "${Fmt.money(sizing.invested, 0)} (${Fmt.pct(sizing.invested / cap, 0, signed = false)})")
        KvRow("Target at ${rr.trimEnd('0').trimEnd('.')}:1", "${Fmt.money(sizing.target, 1)} (${Fmt.pct(sizing.target / e - 1)})")
        KvRow("Gain if the target is hit", Fmt.signedMoney(sizing.gain), c.up)
        KvRow("Wins needed to break even", "1 in ${Fmt.num(1 + ratio, 0)} trades, before costs")
    }
}

@Composable
private fun NumField(label: String, value: String, onChange: (String) -> Unit, modifier: Modifier) {
    val c = TT.colors
    OutlinedTextField(
        value = value,
        onValueChange = { v ->
            val decimalComma = DecimalFormatSymbols.getInstance().decimalSeparator == ','
            onChange((if (decimalComma) v.replace(',', '.') else v).filter { it.isDigit() || it == '.' })
        },
        label = { Text(label) },
        singleLine = true,
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
        modifier = modifier.padding(bottom = 6.dp),
        textStyle = MaterialTheme.typography.labelMedium.copy(fontSize = MaterialTheme.typography.bodyLarge.fontSize),
        colors = OutlinedTextFieldDefaults.colors(focusedBorderColor = c.text, unfocusedBorderColor = c.border, focusedLabelColor = c.text),
    )
}
