package com.tradingtips.app.ui.screens

import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.tradingtips.app.data.Api
import com.tradingtips.app.data.LiveScan
import com.tradingtips.app.data.rememberLoader
import com.tradingtips.app.ui.components.Eyebrow
import com.tradingtips.app.ui.components.Headline
import com.tradingtips.app.ui.components.LoadBox
import com.tradingtips.app.ui.components.Panel
import com.tradingtips.app.ui.components.SectionHead
import com.tradingtips.app.ui.components.StatusPill
import com.tradingtips.app.ui.theme.TT

@Composable
fun LiveScreen(onStock: (String) -> Unit) {
    val loader = rememberLoader("live", auto = { l: LiveScan -> l.status.marketOpen }) { Api.live() }
    LoadBox(loader) { d ->
        val c = TT.colors
        val empty = if (d.status.marketOpen) "None right now." else
            "The market is closed. This list fills during market hours, 9:15–15:30 IST. Breakouts confirmed at the last close are on the Today tab and in the screener."
        LazyColumn(contentPadding = ScreenPadding) {
            item {
                Eyebrow("Intraday · ~15 min delayed", Modifier.padding(top = 12.dp))
                Spacer(Modifier.height(12.dp))
                Headline("Breaking", "out now", large = true)
                Spacer(Modifier.height(12.dp))
                Text(
                    "Stocks in an uptrend trading above their 20-day high during today's session, on prices about 15 minutes old.",
                    style = MaterialTheme.typography.bodyLarge,
                    color = c.muted,
                )
                Spacer(Modifier.height(12.dp))
                StatusPill(d.status)
                Spacer(Modifier.height(14.dp))
                Panel(padding = 14.dp) {
                    Text(
                        "Nothing here is confirmed. The breakout rule needs a close above resistance on heavy volume. " +
                            "A stock above resistance at 11:00 can close back below it. \"Volume pace\" projects today's volume " +
                            "so far to a full day, so it is rough early in the session.",
                        style = MaterialTheme.typography.bodySmall,
                        color = c.muted,
                    )
                }
                SectionHead("01", "Crossing resistance", trailing = "${d.crossing.size} STOCKS")
                if (d.crossing.isEmpty()) Text(empty, style = MaterialTheme.typography.bodyMedium, color = c.muted)
            }
            items(d.crossing, key = { "c" + it.symbol }) { BreakoutRow(it) { onStock(it.symbol) } }
            item {
                SectionHead("02", "Within 2% of resistance", trailing = "${d.approaching.size} STOCKS")
                if (d.approaching.isEmpty()) Text(empty, style = MaterialTheme.typography.bodyMedium, color = c.muted)
            }
            items(d.approaching, key = { "a" + it.symbol }) { BreakoutRow(it) { onStock(it.symbol) } }
            footer()
        }
    }
}
