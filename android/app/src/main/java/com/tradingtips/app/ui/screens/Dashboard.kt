package com.tradingtips.app.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import com.tradingtips.app.data.Api
import com.tradingtips.app.data.Candle
import com.tradingtips.app.data.Fmt
import com.tradingtips.app.data.LiveRow
import com.tradingtips.app.data.Market
import com.tradingtips.app.data.Overview
import com.tradingtips.app.data.ReplayRow
import com.tradingtips.app.data.Setup
import com.tradingtips.app.data.Loader
import com.tradingtips.app.ui.components.Cell
import com.tradingtips.app.ui.components.Change
import com.tradingtips.app.ui.components.DelayNote
import com.tradingtips.app.ui.components.Disclaimer
import com.tradingtips.app.ui.components.Eyebrow
import com.tradingtips.app.ui.components.Level
import com.tradingtips.app.ui.components.LoadBox
import com.tradingtips.app.ui.components.MonoText
import com.tradingtips.app.ui.components.Panel
import com.tradingtips.app.ui.components.SETUP_LABELS
import com.tradingtips.app.ui.components.SectionHead
import com.tradingtips.app.ui.components.Sparkline
import com.tradingtips.app.ui.components.Stat
import com.tradingtips.app.ui.components.Tag
import com.tradingtips.app.ui.components.toneColor
import com.tradingtips.app.ui.components.universeLabel
import com.tradingtips.app.ui.theme.Serif
import com.tradingtips.app.ui.theme.TT

val ScreenPadding = PaddingValues(start = 20.dp, end = 20.dp, top = 8.dp, bottom = 24.dp)

@Composable
fun DashboardScreen(loader: Loader<Overview>, onStock: (String) -> Unit, onOpen: (String) -> Unit) {
    LoadBox(loader) { d -> Dashboard(d, onStock, onOpen) }
}

@Composable
private fun Dashboard(d: Overview, onStock: (String) -> Unit, onOpen: (String) -> Unit) {
    val c = TT.colors
    LazyColumn(contentPadding = ScreenPadding) {
        item {
            Eyebrow("Swing setups · ${Fmt.date(d.scan.date)}", Modifier.padding(top = 12.dp))
            Spacer(Modifier.height(14.dp))
            Text(
                buildAnnotatedString {
                    append("Read the market\n")
                    withStyle(SpanStyle(fontStyle = FontStyle.Italic, color = c.accentText)) { append("by the rules.") }
                },
                style = MaterialTheme.typography.displayMedium,
                color = c.text,
            )
            Spacer(Modifier.height(14.dp))
            Text(
                "Stocks in the Nifty 50 and Nifty Midcap 150 that match fixed breakout, near-breakout or " +
                    "pullback rules at the latest close. Every level is shown, every past signal is replayed.",
                style = MaterialTheme.typography.bodyLarge,
                color = c.muted,
            )
            Spacer(Modifier.height(20.dp))
            MarketPanel(d.market, d.scan.marketUp)
            Spacer(Modifier.height(12.dp))
            Counts(d)
        }
        if (d.breakouts.isNotEmpty()) {
            item { SectionHead("01", "Breaking out now", trailing = "UNCONFIRMED") }
            items(d.breakouts, key = { "b" + it.symbol }) { BreakoutRow(it) { onStock(it.symbol) } }
            item {
                Text(
                    "See all crossings →",
                    style = MaterialTheme.typography.labelLarge,
                    color = c.accentText,
                    modifier = Modifier.padding(vertical = 10.dp).clickableNoRipple { onOpen("live") },
                )
            }
        }
        item {
            SectionHead(if (d.breakouts.isEmpty()) "01" else "02", "Today's setups", trailing = "${d.scan.setups.size} STOCKS")
            if (!d.scan.marketUp) {
                Text(
                    "The Nifty 50 is below its 50-day average, so the rules look for no new setups today. Most stocks fall when the market falls.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = c.muted,
                )
            } else if (d.scan.setups.isEmpty()) {
                Text("No stock matched the rules at the last close.", style = MaterialTheme.typography.bodyMedium, color = c.muted)
            }
        }
        items(d.scan.setups, key = { it.ticker }) { s ->
            SetupCard(s, onClick = { onStock(s.symbol) })
            Spacer(Modifier.height(12.dp))
        }
        if (d.replay.isNotEmpty()) {
            item {
                SectionHead(if (d.breakouts.isEmpty()) "02" else "03", "Last 6 months, replayed")
                ReplayTable(d.replay)
                Text(
                    "Open the track record →",
                    style = MaterialTheme.typography.labelLarge,
                    color = c.accentText,
                    modifier = Modifier.padding(vertical = 12.dp).clickableNoRipple { onOpen("record") },
                )
            }
        }
        item {
            DelayNote(Modifier.padding(top = 12.dp))
            Disclaimer()
        }
    }
}

@Composable
private fun MarketPanel(m: Market, marketUp: Boolean) {
    val c = TT.colors
    Panel(ink = true) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text("NIFTY 50", style = MaterialTheme.typography.labelSmall, color = c.inkFg.copy(alpha = 0.7f), modifier = Modifier.weight(1f))
            val live = m.live
            Text(
                if (live != null) "DELAYED · ${Fmt.time(live.time)} IST" else "CLOSE · ${Fmt.shortDate(m.date).uppercase()}",
                style = MaterialTheme.typography.labelSmall,
                color = c.inkFg.copy(alpha = 0.7f),
            )
        }
        Spacer(Modifier.height(6.dp))
        Row(verticalAlignment = Alignment.Bottom) {
            Text(
                Fmt.num(m.live?.price ?: m.close),
                fontFamily = Serif,
                style = MaterialTheme.typography.displayMedium,
                color = c.inkFg,
            )
            Spacer(Modifier.width(12.dp))
            Change(m.live?.change ?: m.change, size = 14, modifier = Modifier.padding(bottom = 8.dp))
        }
        Spacer(Modifier.height(10.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(
                Modifier.clip(CircleShape).background(if (marketUp) c.accent else c.down).padding(horizontal = 10.dp, vertical = 4.dp),
            ) {
                Text(
                    if (marketUp) "ABOVE 50-DAY AVG" else "BELOW 50-DAY AVG",
                    style = MaterialTheme.typography.labelSmall.copy(fontWeight = FontWeight.Bold),
                    color = if (marketUp) c.accentFg else Color.White,
                )
            }
            Spacer(Modifier.width(10.dp))
            Text(
                if (marketUp) "Setups allowed" else "No new setups",
                style = MaterialTheme.typography.bodySmall,
                color = c.inkFg.copy(alpha = 0.75f),
            )
            Spacer(Modifier.weight(1f))
            Text("1M ", style = MaterialTheme.typography.labelSmall, color = c.inkFg.copy(alpha = 0.6f))
            Change(m.change1m, size = 12)
        }
    }
}

@Composable
private fun Counts(d: Overview) {
    val c = TT.colors
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        SETUP_LABELS.forEach { (kind, label) ->
            Panel(Modifier.weight(1f), padding = 14.dp) {
                Text("${d.scan.counts[kind] ?: 0}", style = MaterialTheme.typography.headlineLarge, color = c.text)
                Text(label, style = MaterialTheme.typography.bodySmall, color = c.muted, maxLines = 1)
            }
        }
    }
    Text(
        "out of ${d.scan.stocks} stocks scanned",
        style = MaterialTheme.typography.labelSmall,
        color = c.muted,
        modifier = Modifier.padding(top = 8.dp),
    )
}

@Composable
fun SetupCard(s: Setup, onClick: () -> Unit) {
    val c = TT.colors
    val spark by produceState<List<Candle>>(emptyList(), s.symbol) {
        value = runCatching { Api.chart(s.symbol, 66).candles }.getOrDefault(emptyList())
    }
    val p = s.progress?.takeIf { it.live }
    Panel(onClick = onClick) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            MonoText("No. %02d".format(s.rank), size = 11, color = c.muted)
            Spacer(Modifier.weight(1f))
            Tag(s.label, kind = s.kind)
        }
        Spacer(Modifier.height(10.dp))
        Row(verticalAlignment = Alignment.Bottom) {
            Text(s.symbol, style = MaterialTheme.typography.headlineLarge, color = c.text, modifier = Modifier.weight(1f))
            Column(horizontalAlignment = Alignment.End) {
                MonoText(Fmt.money(p?.price ?: s.close), size = 16, weight = FontWeight.Bold)
                if (p != null) Change(p.change, size = 12)
                else Text("close ${Fmt.shortDate(s.date)}", style = MaterialTheme.typography.labelSmall, color = c.muted)
            }
        }
        Spacer(Modifier.height(6.dp))
        Text("${s.symbol} ${s.reason}.", style = MaterialTheme.typography.bodyMedium, color = c.muted)
        if (p?.status != null && p.status != "watching") {
            Spacer(Modifier.height(8.dp))
            val (text, kind) = when (p.status) {
                "above_resistance" -> "Above resistance now, unconfirmed" to "breakout"
                "reached_target" -> "Touched the target today" to "up"
                "below_stop" -> "Fell to the stop-loss today" to "down"
                else -> p.status to null
            }
            Tag(text, kind = kind)
        }
        Spacer(Modifier.height(10.dp))
        Sparkline(
            spark,
            listOfNotNull(
                Level(s.stop, "Stop", c.down),
                Level(s.target, "Target", c.up),
                s.resistance?.let { Level(it, "Resistance", c.muted) },
            ),
            livePrice = p?.price,
        )
        Spacer(Modifier.height(10.dp))
        Row(Modifier.fillMaxWidth()) {
            Stat("Stop-loss", Fmt.money(s.stop, 1), Modifier.weight(1f), valueColor = c.down, note = Fmt.pct(-(s.riskPct ?: 0.0)))
            Stat("Target", Fmt.money(s.target, 1), Modifier.weight(1f), valueColor = c.up, note = Fmt.pct(s.rewardPct))
            Stat("Reward : risk", "${(s.rewardToRisk ?: 3.0).toInt()} : 1", Modifier.weight(1f), note = "≤ ${s.maxHoldDays ?: 20} days")
        }
        if (p?.position != null) {
            Spacer(Modifier.height(8.dp))
            ProgressBar(p.position)
        }
    }
}

/** Where the live price sits between stop-loss (0) and target (1). */
@Composable
fun ProgressBar(position: Double) {
    val c = TT.colors
    val f = position.coerceIn(0.0, 1.0).toFloat()
    Column {
        Box(Modifier.fillMaxWidth().height(6.dp).clip(CircleShape).background(c.surface2)) {
            Box(Modifier.fillMaxWidth(f).fillMaxHeight().clip(CircleShape).background(c.accent))
        }
        Row(Modifier.fillMaxWidth().padding(top = 4.dp)) {
            Text("STOP", style = MaterialTheme.typography.labelSmall, color = c.down, modifier = Modifier.weight(1f))
            Text("TARGET", style = MaterialTheme.typography.labelSmall, color = c.up)
        }
    }
}

@Composable
fun BreakoutRow(r: LiveRow, onClick: () -> Unit) {
    val c = TT.colors
    Panel(Modifier.padding(bottom = 8.dp), onClick = onClick, padding = 14.dp) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(r.symbol, style = MaterialTheme.typography.titleMedium, color = c.text)
                Text(universeLabel(r.universe), style = MaterialTheme.typography.labelSmall, color = c.muted)
            }
            Column(horizontalAlignment = Alignment.End) {
                MonoText(Fmt.money(r.price), size = 14, weight = FontWeight.Bold)
                Change(r.change, size = 12)
            }
        }
        Spacer(Modifier.height(8.dp))
        Row {
            Stat("Resistance", Fmt.money(r.nextResistance, 1), Modifier.weight(1f))
            Stat(if ((r.aboveResistance ?: 0.0) >= 0) "Above it" else "Gap", Fmt.pct(r.aboveResistance), Modifier.weight(1f), valueColor = toneColor(r.aboveResistance))
            Stat(
                "Volume pace",
                Fmt.times(r.volumePace),
                Modifier.weight(1f),
                valueColor = if ((r.volumePace ?: 0.0) >= 1.5) c.up else c.text,
            )
        }
        Text("Day ${Fmt.money(r.dayLow, 1)} – ${Fmt.money(r.dayHigh, 1)} · as of ${Fmt.time(r.time)}", style = MaterialTheme.typography.labelSmall, color = c.muted)
    }
}

@Composable
fun ReplayTable(rows: List<ReplayRow>) {
    val c = TT.colors
    Panel(padding = 14.dp) {
        Row(Modifier.padding(bottom = 6.dp)) {
            Cell("SETUP", 2.2f, c.muted, end = false)
            Cell("TRADES", 1.2f, c.muted)
            Cell("WON", 1f, c.muted)
            Cell("AVG", 1.1f, c.muted)
            Cell("₹ RESULT", 1.6f, c.muted)
        }
        rows.forEach { r ->
            Box(Modifier.fillMaxWidth().height(1.dp).background(c.border))
            Row(Modifier.padding(vertical = 9.dp)) {
                Cell(r.label, 2.2f, end = false, bold = r.setup == "all")
                Cell("${r.trades}", 1.2f)
                Cell(Fmt.pct(r.madeMoney, 0, signed = false), 1f)
                Cell(Fmt.pct(r.avgReturn), 1.1f, toneColor(r.avgReturn))
                Cell(Fmt.signedMoney(r.rupees), 1.6f, toneColor(r.rupees), bold = true)
            }
        }
        Text(
            "₹10,000 per trade after 0.25% costs. \"Won\" is the share of finished trades that made money.",
            style = MaterialTheme.typography.bodySmall,
            color = c.muted,
            modifier = Modifier.padding(top = 6.dp),
        )
    }
}

fun LazyListScope.footer() {
    item {
        DelayNote(Modifier.padding(top = 12.dp))
        Disclaimer()
    }
}
