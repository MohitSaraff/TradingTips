package com.tradingtips.app.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.tradingtips.app.data.Api
import com.tradingtips.app.data.Candidate
import com.tradingtips.app.data.Fmt
import com.tradingtips.app.data.rememberLoader
import com.tradingtips.app.ui.components.Bullet
import com.tradingtips.app.ui.components.Eyebrow
import com.tradingtips.app.ui.components.Headline
import com.tradingtips.app.ui.components.LoadBox
import com.tradingtips.app.ui.components.MonoText
import com.tradingtips.app.ui.components.Panel
import com.tradingtips.app.ui.components.SectionHead
import com.tradingtips.app.ui.components.Tag
import com.tradingtips.app.ui.theme.TT

val SCREEN_LABELS = mapOf(
    "rsi_oversold" to ("RSI oversold" to "the 14-day RSI is below 30, so the price has fallen sharply lately."),
    "above_sma" to ("Above the 200-day average" to "the long-term trend is up."),
    "pe_below_sector_median" to ("P/E below its sector median" to "cheaper than similar companies relative to profit."),
    "positive_revenue_growth" to ("Revenue growing" to "sales rose compared with a year ago."),
    "low_debt" to ("Low debt" to "debt is less than equity."),
)

@Composable
fun LongTermScreen(onStock: (String) -> Unit) {
    val loader = rememberLoader("long-term") { Api.longTerm() }
    LoadBox(loader) { d ->
        val c = TT.colors
        LazyColumn(contentPadding = ScreenPadding) {
            item {
                Eyebrow("Weekly · after Friday's close", Modifier.padding(top = 12.dp))
                Spacer(Modifier.height(12.dp))
                Headline("Long-term", "screen", large = true)
                Spacer(Modifier.height(12.dp))
                Text(
                    "A weekly list of Nifty 50 companies that pass at least two simple quality and value screens. " +
                        "It is rebuilt after Friday's close. These are companies to research, not a buy list, and a weekly " +
                        "list is not meant for daily trading.",
                    style = MaterialTheme.typography.bodyLarge,
                    color = c.muted,
                )
                SectionHead("01", "This week", trailing = "${d.candidates.size} COMPANIES")
                Text(
                    if (d.candidates.isEmpty()) "No company passed ${d.minScreensPassed ?: 2} screens this week."
                    else "Prices from the ${Fmt.date(d.date)} close. Ranked by screens passed, then signal strength.",
                    style = MaterialTheme.typography.bodySmall,
                    color = c.muted,
                    modifier = Modifier.padding(bottom = 10.dp),
                )
            }
            items(d.candidates, key = { it.ticker }) { Candidate(it, onStock) }
            item {
                SectionHead("02", "The screens")
                d.screens.forEach { key ->
                    val (name, text) = SCREEN_LABELS[key] ?: (key to "")
                    Bullet("$name: $text")
                }
            }
            footer()
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Candidate(cand: Candidate, onStock: (String) -> Unit) {
    val c = TT.colors
    Panel(Modifier.padding(bottom = 12.dp), onClick = if (cand.page) ({ onStock(cand.symbol) }) else null) {
        Row(verticalAlignment = Alignment.Bottom) {
            Text(cand.symbol, style = MaterialTheme.typography.headlineLarge, color = c.text, modifier = Modifier.weight(1f))
            MonoText(Fmt.money(cand.price), size = 15, weight = FontWeight.Bold)
        }
        Text(
            listOfNotNull(cand.fundamentals.name, cand.fundamentals.sector).joinToString(" · "),
            style = MaterialTheme.typography.bodySmall,
            color = c.muted,
        )
        Spacer(Modifier.height(10.dp))
        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            cand.screens.forEach { Tag(SCREEN_LABELS[it]?.first ?: it) }
        }
        Spacer(Modifier.height(10.dp))
        cand.reasons.forEach { Bullet(it) }
        if (cand.news.isNotEmpty()) {
            Spacer(Modifier.height(8.dp))
            Text("HEADLINES", style = MaterialTheme.typography.labelSmall, color = c.muted)
            cand.news.take(3).forEach { Bullet(it, color = c.muted) }
        }
    }
}
