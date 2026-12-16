package com.tradingtips.app.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.tradingtips.app.data.Fmt
import com.tradingtips.app.data.Loader
import com.tradingtips.app.data.Status
import com.tradingtips.app.ui.theme.Mono
import com.tradingtips.app.ui.theme.TT

val CardShape = RoundedCornerShape(22.dp)
val SmallShape = RoundedCornerShape(12.dp)

const val DISCLAIMER =
    "Not financial advice. This is an educational research tool, not a recommendation to buy or sell any " +
        "security. Screens can be wrong, data can be stale or inaccurate, and you can lose money in the stock " +
        "market. Do your own research and consider consulting a SEBI-registered investment adviser before investing."

val SETUP_LABELS = linkedMapOf("breakout" to "Breakout", "near_breakout" to "Near breakout", "pullback" to "Pullback")

fun universeLabel(u: String?) = when (u) {
    "nifty50" -> "Nifty 50"
    "midcap150" -> "Midcap 150"
    else -> u ?: ""
}

/** Mono, upper-case kicker shown above headlines, like the site's `.eyebrow`. */
@Composable
fun Eyebrow(text: String, modifier: Modifier = Modifier, color: Color = TT.colors.muted) {
    Row(modifier, verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.size(7.dp).clip(CircleShape).background(TT.colors.accent))
        Spacer(Modifier.width(8.dp))
        Text(text.uppercase(), style = MaterialTheme.typography.labelSmall, color = color)
    }
}

/** Serif headline with an optional italic tail: "Breaking *out now*". */
@Composable
fun Headline(text: String, italic: String? = null, modifier: Modifier = Modifier, large: Boolean = false) {
    val style = if (large) MaterialTheme.typography.displayMedium else MaterialTheme.typography.headlineLarge
    Text(
        buildAnnotatedString {
            append(text)
            if (italic != null) {
                append(" ")
                withStyle(SpanStyle(fontStyle = FontStyle.Italic, color = TT.colors.accentText)) { append(italic) }
            }
        },
        style = style,
        color = TT.colors.text,
        modifier = modifier.semantics { heading() },
    )
}

@Composable
fun SectionHead(number: String, title: String, modifier: Modifier = Modifier, trailing: String? = null) {
    Column(modifier.fillMaxWidth().padding(top = 28.dp, bottom = 12.dp)) {
        Box(Modifier.fillMaxWidth().height(1.dp).background(TT.colors.text))
        Row(Modifier.fillMaxWidth().padding(top = 10.dp), verticalAlignment = Alignment.Bottom) {
            Text(number, style = MaterialTheme.typography.labelMedium, color = TT.colors.muted)
            Spacer(Modifier.width(12.dp))
            Text(
                title,
                style = MaterialTheme.typography.headlineSmall,
                color = TT.colors.text,
                modifier = Modifier.weight(1f).semantics { heading() },
            )
            if (trailing != null) Text(trailing, style = MaterialTheme.typography.labelMedium, color = TT.colors.muted)
        }
    }
}

@Composable
fun Panel(
    modifier: Modifier = Modifier,
    ink: Boolean = false,
    onClick: (() -> Unit)? = null,
    padding: Dp = 18.dp,
    content: @Composable ColumnScope.() -> Unit,
) {
    val c = TT.colors
    val clickable = if (onClick != null) Modifier.clickable(role = Role.Button, onClick = onClick) else Modifier
    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = CardShape,
        color = if (ink) c.ink else c.surface,
        contentColor = if (ink) c.inkFg else c.text,
        border = if (ink) null else BorderStroke(1.dp, c.border),
    ) {
        Column(clickable.padding(padding), content = content)
    }
}

@Composable
fun Tag(text: String, modifier: Modifier = Modifier, kind: String? = null) {
    val c = TT.colors
    val (bg, fg) = when (kind) {
        "breakout" -> c.accent to c.accentFg
        "near_breakout" -> c.ink to c.inkFg
        "pullback" -> Color.Transparent to c.text
        "up" -> c.up.copy(alpha = 0.14f) to c.up
        "down" -> c.down.copy(alpha = 0.14f) to c.down
        "warn" -> c.warn.copy(alpha = 0.16f) to c.warn
        else -> c.surface2 to c.text
    }
    Text(
        text.uppercase(),
        style = MaterialTheme.typography.labelSmall.copy(fontWeight = FontWeight.Bold),
        color = fg,
        modifier = modifier
            .clip(CircleShape)
            .background(bg)
            .then(if (kind == "pullback") Modifier.border(1.dp, c.text, CircleShape) else Modifier)
            .padding(horizontal = 10.dp, vertical = 4.dp),
    )
}

@Composable
fun toneColor(v: Double?): Color = when {
    v == null || v.isNaN() || v == 0.0 -> TT.colors.muted
    v > 0 -> TT.colors.up
    else -> TT.colors.down
}

@Composable
fun Change(v: Double?, modifier: Modifier = Modifier, size: Int = 13, decimals: Int = 1) {
    val arrow = when {
        v == null || v == 0.0 -> ""
        v > 0 -> "▲ "
        else -> "▼ "
    }
    Text(
        arrow + Fmt.pct(v, decimals),
        color = toneColor(v),
        fontFamily = Mono,
        fontWeight = FontWeight.SemiBold,
        fontSize = size.sp,
        modifier = modifier,
    )
}

@Composable
fun MonoText(text: String, modifier: Modifier = Modifier, size: Int = 14, color: Color = TT.colors.text, weight: FontWeight = FontWeight.Medium) {
    Text(text, fontFamily = Mono, fontSize = size.sp, fontWeight = weight, color = color, modifier = modifier)
}

/** Label over value, used in key-number grids. */
@Composable
fun Stat(label: String, value: String, modifier: Modifier = Modifier, valueColor: Color = TT.colors.text, note: String? = null) {
    Column(modifier.padding(vertical = 6.dp)) {
        Text(label.uppercase(), style = MaterialTheme.typography.labelSmall, color = TT.colors.muted)
        Spacer(Modifier.height(3.dp))
        MonoText(value, size = 15, color = valueColor, weight = FontWeight.SemiBold)
        if (note != null) Text(note, style = MaterialTheme.typography.bodySmall, color = TT.colors.muted)
    }
}

@Composable
fun StatGrid(items: List<Triple<String, String, Color?>>, columns: Int = 2) {
    Column {
        items.chunked(columns).forEach { row ->
            Row(Modifier.fillMaxWidth()) {
                row.forEach { (label, value, color) ->
                    Stat(label, value, Modifier.weight(1f), valueColor = color ?: TT.colors.text)
                }
                repeat(columns - row.size) { Spacer(Modifier.weight(1f)) }
            }
        }
    }
}

@Composable
fun KvRow(label: String, value: String, valueColor: Color = TT.colors.text) {
    Row(Modifier.fillMaxWidth().padding(vertical = 7.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(label, style = MaterialTheme.typography.bodyMedium, color = TT.colors.muted, modifier = Modifier.weight(1f))
        MonoText(value, size = 14, color = valueColor, weight = FontWeight.SemiBold)
    }
    Box(Modifier.fillMaxWidth().height(1.dp).background(TT.colors.border))
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun <T> ChipRow(options: List<Pair<T, String>>, selected: T, onSelect: (T) -> Unit, modifier: Modifier = Modifier) {
    FlowRow(modifier, horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        options.forEach { (value, label) -> Chip(label, value == selected) { onSelect(value) } }
    }
}

@Composable
fun Chip(label: String, active: Boolean, modifier: Modifier = Modifier, onClick: () -> Unit) {
    val c = TT.colors
    Text(
        label,
        style = MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.SemiBold),
        color = if (active) c.inkFg else c.text,
        modifier = modifier
            .clip(CircleShape)
            .background(if (active) c.ink else Color.Transparent)
            .border(1.dp, if (active) c.ink else c.border, CircleShape)
            .clickable(role = Role.Tab, onClick = onClick)
            .padding(horizontal = 12.dp, vertical = 7.dp),
    )
}

/** "Delayed · 14:45 IST" when today's prices exist, otherwise the close date. */
@Composable
fun StatusPill(status: Status?, modifier: Modifier = Modifier) {
    val c = TT.colors
    val live = status?.liveSession != null && status.liveSession > (status.dailyDate ?: "")
    val text = when {
        status == null -> "Loading"
        live -> "Delayed · ${Fmt.time(status.liveTime)} IST"
        else -> "Close · ${Fmt.shortDate(status.dailyDate)}"
    }
    Row(
        modifier.clip(CircleShape).background(c.surface2).padding(horizontal = 10.dp, vertical = 5.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(Modifier.size(6.dp).clip(CircleShape).background(if (status?.marketOpen == true) c.up else c.muted))
        Spacer(Modifier.width(6.dp))
        Text(text, style = MaterialTheme.typography.labelSmall, color = c.text)
    }
}

@Composable
fun DelayNote(modifier: Modifier = Modifier) {
    Text(
        "Prices ~15 min delayed · Educational, not investment advice",
        style = MaterialTheme.typography.labelSmall,
        color = TT.colors.muted,
        modifier = modifier,
    )
}

@Composable
fun Disclaimer(modifier: Modifier = Modifier) {
    Column(modifier.fillMaxWidth().padding(top = 28.dp, bottom = 24.dp)) {
        Box(Modifier.fillMaxWidth().height(1.dp).background(TT.colors.border))
        Spacer(Modifier.height(14.dp))
        Text("IMPORTANT", style = MaterialTheme.typography.labelSmall, color = TT.colors.muted)
        Spacer(Modifier.height(6.dp))
        Text(DISCLAIMER, style = MaterialTheme.typography.bodySmall, color = TT.colors.muted)
        Spacer(Modifier.height(8.dp))
        Text(
            "Data: Yahoo Finance, about 15 minutes delayed during market hours. It can be late, missing or wrong.",
            style = MaterialTheme.typography.bodySmall,
            color = TT.colors.muted,
        )
    }
}

@Composable
fun Bullet(text: String, modifier: Modifier = Modifier, color: Color = TT.colors.text) {
    Row(modifier.padding(vertical = 4.dp)) {
        Text("—", color = TT.colors.accentText, style = MaterialTheme.typography.bodyMedium)
        Spacer(Modifier.width(10.dp))
        Text(text, style = MaterialTheme.typography.bodyMedium, color = color)
    }
}

/** Shows a spinner, an error with retry, or [content] with pull-to-refresh. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun <T> LoadBox(loader: Loader<T>, modifier: Modifier = Modifier, content: @Composable (T) -> Unit) {
    val data = loader.data
    val error = loader.error
    when {
        data != null -> PullToRefreshBox(
            isRefreshing = loader.refreshing,
            onRefresh = { loader.refresh() },
            modifier = modifier.fillMaxSize(),
        ) { content(data) }
        error != null -> Message(
            title = if (error.warmingUp) "Waking up the server" else "Couldn't load this",
            body = error.message ?: "",
            busy = error.warmingUp,
            action = "Try again",
            onAction = { loader.refresh() },
        )
        else -> Message(title = "Loading market data", body = "Reading the latest delayed prices…", busy = true)
    }
}

@Composable
fun Message(title: String, body: String, busy: Boolean = false, action: String? = null, onAction: () -> Unit = {}) {
    Column(
        Modifier.fillMaxSize().padding(32.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        if (busy) {
            CircularProgressIndicator(color = TT.colors.text, strokeWidth = 2.dp, modifier = Modifier.size(28.dp))
            Spacer(Modifier.height(20.dp))
        }
        Text(title, style = MaterialTheme.typography.headlineMedium, color = TT.colors.text, textAlign = TextAlign.Center)
        Spacer(Modifier.height(8.dp))
        Text(body, style = MaterialTheme.typography.bodyMedium, color = TT.colors.muted, textAlign = TextAlign.Center)
        if (action != null) {
            Spacer(Modifier.height(18.dp))
            OutlinedButton(onClick = onAction, border = BorderStroke(1.dp, TT.colors.text)) {
                Text(action, color = TT.colors.text)
            }
        }
    }
}

@Composable
fun RowScope.Cell(text: String, weight: Float, color: Color = TT.colors.text, end: Boolean = true, bold: Boolean = false) {
    Text(
        text,
        modifier = Modifier.weight(weight),
        textAlign = if (end) TextAlign.End else TextAlign.Start,
        fontFamily = Mono,
        fontSize = 12.sp,
        fontWeight = if (bold) FontWeight.Bold else FontWeight.Medium,
        color = color,
        maxLines = 1,
    )
}
