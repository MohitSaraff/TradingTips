package com.tradingtips.app.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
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
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Clear
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.tradingtips.app.data.Cache
import com.tradingtips.app.data.Fmt
import com.tradingtips.app.data.Screener
import com.tradingtips.app.data.ScreenerRow
import com.tradingtips.app.data.rememberLoader
import com.tradingtips.app.ui.components.ChipRow
import com.tradingtips.app.ui.components.Change
import com.tradingtips.app.ui.components.Chip
import com.tradingtips.app.ui.components.Eyebrow
import com.tradingtips.app.ui.components.Headline
import com.tradingtips.app.ui.components.LoadBox
import com.tradingtips.app.ui.components.MonoText
import com.tradingtips.app.ui.components.SETUP_LABELS
import com.tradingtips.app.ui.components.StatusPill
import com.tradingtips.app.ui.components.Tag
import com.tradingtips.app.ui.components.universeLabel
import com.tradingtips.app.ui.theme.TT

private enum class Sort(val label: String, val key: (ScreenerRow) -> Double?) {
    TODAY("Today", { r -> r.live.change.takeIf { r.live.live } ?: r.change }),
    MONTH("1 month", { it.change1m }),
    QUARTER("3 months", { it.change3m }),
    NEAR("Near resistance", { r -> r.toResistance?.let { -it } }),
    VOLUME("Volume", { it.volumeRatio }),
    RSI("RSI", { it.rsi }),
    PE("Low P/E", { r -> r.pe?.takeIf { it > 0 }?.let { -it } }),
}

@Composable
fun ScreenerScreen(onStock: (String) -> Unit, focusSearch: Boolean = false) {
    val loader = rememberLoader("screener", auto = { s: Screener -> s.status.marketOpen }) { Cache.screener() }
    LoadBox(loader) { d -> ScreenerList(d, onStock, focusSearch) }
}

@Composable
private fun ScreenerList(d: Screener, onStock: (String) -> Unit, focusSearch: Boolean) {
    val c = TT.colors
    var query by rememberSaveable { mutableStateOf("") }
    var universe by rememberSaveable { mutableStateOf("all") }
    var setup by rememberSaveable { mutableStateOf("any") }
    var uptrendOnly by rememberSaveable { mutableStateOf(false) }
    var sort by rememberSaveable { mutableStateOf(Sort.TODAY) }
    val focus = remember { FocusRequester() }
    val focusManager = LocalFocusManager.current
    LaunchedEffect(focusSearch) { if (focusSearch) focus.requestFocus() }

    val rows = remember(d, query, universe, setup, uptrendOnly, sort) {
        val q = query.trim().lowercase()
        d.rows.asSequence()
            .filter { q.isEmpty() || it.symbol.lowercase().contains(q) || (it.name ?: "").lowercase().contains(q) || (it.sector ?: "").lowercase().contains(q) }
            .filter { universe == "all" || it.universe == universe }
            .filter { setup == "any" || (setup == "none" && it.setup == null) || it.setup == setup }
            .filter { !uptrendOnly || it.uptrend }
            .sortedByDescending { sort.key(it) ?: Double.NEGATIVE_INFINITY }
            .toList()
    }

    LazyColumn(contentPadding = ScreenPadding) {
        item {
            Eyebrow("${d.rows.size} stocks · Nifty 50 + Midcap 150", Modifier.padding(top = 12.dp))
            Spacer(Modifier.height(12.dp))
            Headline("Screener", large = true)
            Spacer(Modifier.height(10.dp))
            StatusPill(d.status)
            Spacer(Modifier.height(14.dp))
            OutlinedTextField(
                value = query,
                onValueChange = { query = it },
                modifier = Modifier.fillMaxWidth().focusRequester(focus),
                placeholder = { Text("Search symbol, company or sector") },
                leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                trailingIcon = {
                    if (query.isNotEmpty()) IconButton(onClick = { query = "" }) { Icon(Icons.Default.Clear, contentDescription = "Clear search") }
                },
                singleLine = true,
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                keyboardActions = KeyboardActions(onSearch = { focusManager.clearFocus() }),
                shape = MaterialTheme.shapes.extraLarge,
                colors = OutlinedTextFieldDefaults.colors(
                    focusedBorderColor = c.text,
                    unfocusedBorderColor = c.border,
                    focusedContainerColor = c.surface,
                    unfocusedContainerColor = c.surface,
                ),
            )
            Spacer(Modifier.height(12.dp))
            Label("Index")
            ChipRow(listOf("all" to "All", "nifty50" to "Nifty 50", "midcap150" to "Midcap 150"), universe, { universe = it })
            Spacer(Modifier.height(10.dp))
            Label("Setup at the last close")
            ChipRow(listOf("any" to "Any") + SETUP_LABELS.toList(), setup, { setup = it })
            Spacer(Modifier.height(10.dp))
            Chip("Uptrend only", uptrendOnly) { uptrendOnly = !uptrendOnly }
            Spacer(Modifier.height(10.dp))
            Label("Sort by")
            ChipRow(Sort.entries.map { it to it.label }, sort, { sort = it })
            Spacer(Modifier.height(14.dp))
            Text("${rows.size} match", style = MaterialTheme.typography.labelMedium, color = c.muted)
            Spacer(Modifier.height(6.dp))
        }
        items(rows, key = { it.ticker }) { r -> ScreenerItem(r, sort) { onStock(r.symbol) } }
        if (rows.isEmpty()) item {
            Text("No stock matches these filters.", style = MaterialTheme.typography.bodyMedium, color = c.muted, modifier = Modifier.padding(vertical = 20.dp))
        }
        footer()
    }
}

@Composable
private fun Label(text: String) {
    Text(text.uppercase(), style = MaterialTheme.typography.labelSmall, color = TT.colors.muted, modifier = Modifier.padding(bottom = 6.dp))
}

@Composable
private fun ScreenerItem(r: ScreenerRow, sort: Sort, onClick: () -> Unit) {
    val c = TT.colors
    val live = r.live.live
    Column(Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = onClick)) {
        Box(Modifier.fillMaxWidth().height(1.dp).background(c.border))
        Row(Modifier.padding(vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(r.symbol, style = MaterialTheme.typography.titleMedium, color = c.text)
                    if (r.setup != null) {
                        Spacer(Modifier.width(8.dp))
                        Tag(SETUP_LABELS[r.setup] ?: r.setup, kind = r.setup)
                    }
                }
                Text(
                    listOfNotNull(r.name, universeLabel(r.universe)).joinToString(" · "),
                    style = MaterialTheme.typography.bodySmall,
                    color = c.muted,
                    maxLines = 1,
                )
                Spacer(Modifier.height(4.dp))
                Text(
                    when (sort) {
                        Sort.MONTH -> "1M ${Fmt.pct(r.change1m)} · 3M ${Fmt.pct(r.change3m)}"
                        Sort.QUARTER -> "3M ${Fmt.pct(r.change3m)} · from 52w high ${Fmt.pct(r.fromHigh)}"
                        Sort.NEAR -> "Resistance ${Fmt.pct(r.toResistance, signed = false)} above · ${if (r.uptrend) "uptrend" else "no uptrend"}"
                        Sort.VOLUME -> "Volume ${Fmt.times(r.volumeRatio)} usual · RSI ${Fmt.num(r.rsi, 0)}"
                        Sort.RSI -> "RSI ${Fmt.num(r.rsi, 0)} · ${if (r.uptrend) "uptrend" else "no uptrend"}"
                        Sort.PE -> "P/E ${Fmt.num(r.pe, 1)} · ${r.sector ?: "—"}"
                        Sort.TODAY -> "RSI ${Fmt.num(r.rsi, 0)} · Vol ${Fmt.times(r.volumeRatio)} · ${if (r.uptrend) "uptrend" else "no uptrend"}"
                    },
                    style = MaterialTheme.typography.labelSmall,
                    color = c.muted,
                )
            }
            Column(horizontalAlignment = Alignment.End) {
                MonoText(Fmt.money(if (live) r.live.price else r.close), size = 14, weight = FontWeight.Bold)
                Change(if (live) r.live.change else r.change, size = 12)
            }
        }
    }
}
