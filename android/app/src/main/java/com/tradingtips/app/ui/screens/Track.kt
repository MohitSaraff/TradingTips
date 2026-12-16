package com.tradingtips.app.ui.screens

import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.tradingtips.app.data.Api
import com.tradingtips.app.data.Fmt
import com.tradingtips.app.data.TrackRecord
import com.tradingtips.app.data.rememberLoader
import com.tradingtips.app.ui.components.ChipRow
import com.tradingtips.app.ui.components.EquityCurve
import com.tradingtips.app.ui.components.Eyebrow
import com.tradingtips.app.ui.components.Headline
import com.tradingtips.app.ui.components.LoadBox
import com.tradingtips.app.ui.components.Panel
import com.tradingtips.app.ui.components.SETUP_LABELS
import com.tradingtips.app.ui.components.SectionHead
import com.tradingtips.app.ui.components.Stat
import com.tradingtips.app.ui.components.toneColor
import com.tradingtips.app.ui.theme.TT

@Composable
fun TrackScreen(onStock: (String) -> Unit) {
    var months by rememberSaveable { mutableStateOf(6) }
    var setup by rememberSaveable { mutableStateOf("all") }
    var outcome by rememberSaveable { mutableStateOf("all") }
    val loader = rememberLoader("track", months) { Api.trackRecord(months) }
    LoadBox(loader) { d -> Track(d, months, { months = it }, setup, { setup = it }, outcome, { outcome = it }, onStock) }
}

@Composable
private fun Track(
    d: TrackRecord,
    months: Int,
    onMonths: (Int) -> Unit,
    setup: String,
    onSetup: (String) -> Unit,
    outcome: String,
    onOutcome: (String) -> Unit,
    onStock: (String) -> Unit,
) {
    val c = TT.colors
    val all = d.summary.firstOrNull { it.setup == "all" }
    val trades = remember(d, setup, outcome) {
        d.trades.filter { (setup == "all" || it.setup == setup) && (outcome == "all" || it.outcome == outcome) }.reversed()
    }
    LazyColumn(contentPadding = ScreenPadding) {
        item {
            Eyebrow("Replay · ${Fmt.shortDate(d.start)} – ${Fmt.shortDate(d.end)}", Modifier.padding(top = 12.dp))
            Spacer(Modifier.height(12.dp))
            Headline("Track", "record", large = true)
            Spacer(Modifier.height(12.dp))
            Text(
                "Every signal the rules gave on ${d.stocks} stocks, replayed day by day: ${Fmt.money(d.stake, 0)} per trade, " +
                    "entry at the next open, exit at the stop-loss, the target or after 20 trading days, after 0.25% costs. " +
                    "Hypothetical, not real trades.",
                style = MaterialTheme.typography.bodyLarge,
                color = c.muted,
            )
            Spacer(Modifier.height(14.dp))
            ChipRow(listOf(3 to "3 months", 6 to "6 months", 12 to "12 months"), months, onMonths)
            if (all != null && all.trades > 0) {
                Spacer(Modifier.height(16.dp))
                Panel(ink = true) {
                    Text("RESULT, ALL SETUPS", style = MaterialTheme.typography.labelSmall, color = c.inkFg.copy(alpha = 0.65f))
                    Text(Fmt.signedMoney(all.rupees), style = MaterialTheme.typography.displayMedium, color = if ((all.rupees ?: 0.0) >= 0) c.accent else c.down)
                    Text(
                        "${all.trades} finished trades · ${Fmt.pct(all.madeMoney, 0, signed = false)} made money · ${all.stillOpen ?: 0} still open",
                        style = MaterialTheme.typography.bodySmall,
                        color = c.inkFg.copy(alpha = 0.75f),
                    )
                }
            }
            SectionHead("01", "By setup")
            ReplayTable(d.summary)
            SectionHead("02", "Running result")
            Panel(padding = 14.dp) { EquityCurve(d.curve) }
            SectionHead("03", "Outcomes")
            d.summary.filter { it.trades > 0 }.forEach { r ->
                Panel(Modifier.padding(bottom = 8.dp), padding = 14.dp) {
                    Text(r.label, style = MaterialTheme.typography.titleMedium, color = c.text)
                    Row {
                        Stat("Target", Fmt.pct(r.hitTarget, 0, false), Modifier.weight(1f), c.up)
                        Stat("Stop", Fmt.pct(r.hitStop, 0, false), Modifier.weight(1f), c.down)
                        Stat("Time up", Fmt.pct(r.timeUp, 0, false), Modifier.weight(1f))
                        Stat("Avg days", Fmt.num(r.avgDays, 0), Modifier.weight(1f))
                    }
                    Row {
                        Stat("Best", Fmt.pct(r.best), Modifier.weight(1f), toneColor(r.best))
                        Stat("Worst", Fmt.pct(r.worst), Modifier.weight(1f), toneColor(r.worst))
                        Stat("Average", Fmt.pct(r.avgReturn), Modifier.weight(2f), toneColor(r.avgReturn))
                    }
                }
            }
            SectionHead("04", "Every trade", trailing = "${trades.size}")
            ChipRow(listOf("all" to "All setups") + SETUP_LABELS.toList(), setup, onSetup)
            Spacer(Modifier.height(6.dp))
            ChipRow(
                listOf("all" to "Any result", "target" to "Hit target", "stop" to "Hit stop", "time" to "Time up", "open" to "Still open"),
                outcome,
                onOutcome,
            )
            Spacer(Modifier.height(10.dp))
        }
        items(trades, key = { it.ticker + it.signalDate + it.setup }) { t -> TradeRow(t, showSymbol = true) { onStock(t.symbol) } }
        footer()
    }
}
