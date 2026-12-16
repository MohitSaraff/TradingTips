package com.tradingtips.app.ui.components

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextMeasurer
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.tradingtips.app.data.Candle
import com.tradingtips.app.data.Chart
import com.tradingtips.app.data.Fmt
import com.tradingtips.app.data.Point
import com.tradingtips.app.data.Trade
import com.tradingtips.app.ui.theme.Mono
import com.tradingtips.app.ui.theme.TT
import java.util.Locale
import kotlin.math.max
import kotlin.math.min
import kotlin.math.roundToInt

private val dash = PathEffect.dashPathEffect(floatArrayOf(10f, 8f))

data class Level(val price: Double, val label: String, val color: Color)

private fun DrawScope.hLine(y: Float, color: Color, left: Float = 0f, right: Float = size.width, dashed: Boolean = true) {
    drawLine(color, Offset(left, y), Offset(right, y), strokeWidth = 1.5f, pathEffect = if (dashed) dash else null)
}

private fun linePath(xs: List<Float>, ys: List<Float>): Path = Path().apply {
    xs.indices.forEach { i -> if (i == 0) moveTo(xs[i], ys[i]) else lineTo(xs[i], ys[i]) }
}

/** Compact close-price line for setup cards, with its stop, resistance and target. */
@Composable
fun Sparkline(
    candles: List<Candle>,
    levels: List<Level>,
    modifier: Modifier = Modifier,
    livePrice: Double? = null,
) {
    val c = TT.colors
    Canvas(modifier.fillMaxWidth().height(96.dp).semantics { contentDescription = "Price over the last three months" }) {
        if (candles.size < 2) return@Canvas
        val closes = candles.map { it.close } + listOfNotNull(livePrice)
        val all = closes + levels.map { it.price }
        val lo = all.min()
        val hi = all.max()
        val span = (hi - lo).takeIf { it > 0 } ?: 1.0
        val pad = 6f
        fun y(v: Double) = (pad + (1 - (v - lo) / span) * (size.height - 2 * pad)).toFloat()
        val step = size.width / (closes.size - 1)
        val xs = closes.indices.map { it * step }
        val ys = closes.map { y(it) }
        val fill = linePath(xs, ys).apply {
            lineTo(xs.last(), size.height); lineTo(0f, size.height); close()
        }
        drawPath(fill, Brush.verticalGradient(listOf(c.chart.copy(alpha = 0.16f), Color.Transparent)))
        levels.forEach { hLine(y(it.price), it.color.copy(alpha = 0.85f)) }
        drawPath(linePath(xs, ys), c.chart, style = Stroke(width = 2.4f, cap = StrokeCap.Round))
        drawCircle(c.accent, radius = 6f, center = Offset(xs.last(), ys.last()))
        drawCircle(c.chart, radius = 6f, center = Offset(xs.last(), ys.last()), style = Stroke(2f))
    }
}

enum class Range(val label: String, val days: Int) { M1("1M", 22), M3("3M", 66), M6("6M", 130), Y1("1Y", 250), Y2("2Y", 500) }

private fun average(points: List<Point>): Map<String, Double> = points.associate { it.time to it.value }

/**
 * The stock page chart: candles or a line, moving averages, volume, levels, past signals and a
 * comparison with the Nifty 50. Drag across it to read any day.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun StockChart(
    chart: Chart,
    benchmark: List<Point>,
    trades: List<Trade>,
    levels: List<Level>,
    livePrice: Double?,
    modifier: Modifier = Modifier,
) {
    val c = TT.colors
    var range by rememberSaveable { mutableStateOf(Range.M6) }
    var candlesMode by rememberSaveable { mutableStateOf(true) }
    var showSma by rememberSaveable { mutableStateOf(true) }
    var showVolume by rememberSaveable { mutableStateOf(true) }
    var showLevels by rememberSaveable { mutableStateOf(true) }
    var showSignals by rememberSaveable { mutableStateOf(true) }
    var vsNifty by rememberSaveable { mutableStateOf(false) }
    var cursor by remember(range) { mutableStateOf<Int?>(null) }
    val measurer = rememberTextMeasurer()

    val candles = remember(chart, range) { chart.candles.takeLast(range.days) }
    val sma20 = remember(chart) { average(chart.sma20) }
    val sma50 = remember(chart) { average(chart.sma50) }
    val sma200 = remember(chart) { average(chart.sma200) }
    val volume = remember(chart) { chart.volume.associateBy { it.time } }
    val nifty = remember(benchmark) { benchmark.associate { it.time to it.value } }
    val entries = remember(trades) { trades.associateBy { it.entryDate } }

    Column(modifier) {
        // Readout of the day under the finger, or the latest day.
        if (candles.isNotEmpty()) {
            val i = cursor ?: candles.lastIndex
            val d = candles[i]
            val prev = candles.getOrNull(i - 1)?.close
            val fromStart = d.close / candles.first().close - 1
            Row(Modifier.fillMaxWidth().padding(bottom = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                MonoText(Fmt.date(d.time), size = 12, color = c.muted)
                Spacer(Modifier.weight(1f))
                if (prev != null) Change(d.close / prev - 1, size = 12)
            }
            FlowRow(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                ReadoutItem("O", Fmt.num(d.open))
                ReadoutItem("H", Fmt.num(d.high))
                ReadoutItem("L", Fmt.num(d.low))
                ReadoutItem("C", Fmt.num(d.close))
                volume[d.time]?.let { ReadoutItem("Vol", compact(it.value)) }
                ReadoutItem("Since ${range.label} start", Fmt.pct(fromStart), toneColor(fromStart))
                if (vsNifty) {
                    val n0 = nifty[candles.first().time]
                    val n1 = nifty[d.time]
                    if (n0 != null && n1 != null) ReadoutItem("Nifty", Fmt.pct(n1 / n0 - 1), c.blue)
                }
            }
            Spacer(Modifier.height(8.dp))
        }

        Canvas(
            Modifier
                .fillMaxWidth()
                .height(300.dp)
                .semantics { contentDescription = "Price chart. Drag across it to read each day." }
                .pointerInput(candles) {
                    fun index(x: Float) = ((x / (size.width - AXIS_W)) * candles.size).toInt().coerceIn(0, candles.lastIndex)
                    detectTapGestures { o -> cursor = if (cursor != null) null else index(o.x) }
                }
                .pointerInput(candles) {
                    fun index(x: Float) = ((x / (size.width - AXIS_W)) * candles.size).toInt().coerceIn(0, candles.lastIndex)
                    detectHorizontalDragGestures(
                        onDragStart = { o -> cursor = index(o.x) },
                        onHorizontalDrag = { change, _ -> cursor = index(change.position.x) },
                    )
                },
        ) {
            if (candles.size < 2) return@Canvas
            val plotW = size.width - AXIS_W
            val volH = if (showVolume && !vsNifty) size.height * 0.18f else 0f
            val priceH = size.height - volH - 22f
            val slot = plotW / candles.size
            fun x(i: Int) = i * slot + slot / 2

            if (vsNifty) {
                drawComparison(candles, nifty, ::x, priceH, plotW, measurer, c.chart, c.blue, c.border, c.muted)
            } else {
                val visibleLevels = if (showLevels) levels else emptyList()
                val smaValues = if (showSma) candles.flatMap { d -> listOfNotNull(sma20[d.time], sma50[d.time], sma200[d.time]) } else emptyList()
                val extra = visibleLevels.map { it.price } + listOfNotNull(livePrice) + smaValues
                val lo = min(candles.minOf { it.low }, extra.minOrNull() ?: Double.MAX_VALUE)
                val hi = max(candles.maxOf { it.high }, extra.maxOrNull() ?: -Double.MAX_VALUE)
                val pad = (hi - lo) * 0.06
                val top = hi + pad
                val bottom = lo - pad
                fun y(v: Double) = ((top - v) / (top - bottom) * priceH).toFloat()

                gridAndAxis(bottom, top, ::y, plotW, measurer, c.border, c.muted) { Fmt.num(it, if (it >= 1000) 0 else 1) }

                if (showVolume) {
                    val maxVol = candles.maxOf { volume[it.time]?.value ?: 0.0 }.takeIf { it > 0 } ?: 1.0
                    candles.forEachIndexed { i, d ->
                        val v = volume[d.time] ?: return@forEachIndexed
                        val h = (v.value / maxVol * volH).toFloat()
                        drawRect(
                            (if (d.close >= d.open) c.up else c.down).copy(alpha = 0.35f),
                            topLeft = Offset(x(i) - slot * 0.35f, size.height - 22f - h),
                            size = Size(max(slot * 0.7f, 1f), h),
                        )
                    }
                }

                visibleLevels.forEach { level ->
                    val ly = y(level.price)
                    hLine(ly, level.color, right = plotW)
                    tag(measurer, level.label, Offset(4f, ly - 16f), level.color)
                }

                if (showSma) {
                    listOf(sma20 to c.blue, sma50 to c.warn, sma200 to c.violet).forEach { (series, color) ->
                        val pts = candles.mapIndexedNotNull { i, d -> series[d.time]?.let { Offset(x(i), y(it)) } }
                        if (pts.size > 1) {
                            clipRect(0f, 0f, plotW, priceH) {
                                drawPath(linePath(pts.map { it.x }, pts.map { it.y }), color, style = Stroke(1.6f))
                            }
                        }
                    }
                }

                if (candlesMode) {
                    candles.forEachIndexed { i, d ->
                        val color = if (d.close >= d.open) c.up else c.down
                        drawLine(color, Offset(x(i), y(d.high)), Offset(x(i), y(d.low)), strokeWidth = max(1f, slot * 0.12f))
                        val bodyTop = y(max(d.open, d.close))
                        val bodyH = max(1.5f, y(min(d.open, d.close)) - bodyTop)
                        drawRect(color, Offset(x(i) - slot * 0.36f, bodyTop), Size(max(slot * 0.72f, 1f), bodyH))
                    }
                } else {
                    val xs = candles.indices.map { x(it) }
                    val ys = candles.map { y(it.close) }
                    val fill = linePath(xs, ys).apply { lineTo(xs.last(), priceH); lineTo(xs.first(), priceH); close() }
                    drawPath(fill, Brush.verticalGradient(listOf(c.chart.copy(alpha = 0.18f), Color.Transparent), endY = priceH))
                    drawPath(linePath(xs, ys), c.chart, style = Stroke(2.4f, cap = StrokeCap.Round))
                }

                if (showSignals) {
                    candles.forEachIndexed { i, d ->
                        val t = entries[d.time] ?: return@forEachIndexed
                        val color = when (t.outcome) {
                            "target" -> c.up
                            "stop" -> c.down
                            "open" -> c.accentText
                            else -> c.muted
                        }
                        val tipY = y(d.low) + 8f
                        val p = Path().apply {
                            moveTo(x(i), tipY); lineTo(x(i) - 9f, tipY + 14f); lineTo(x(i) + 9f, tipY + 14f); close()
                        }
                        drawPath(p, color)
                    }
                }

                if (livePrice != null) {
                    val ly = y(livePrice)
                    hLine(ly, c.accentText, right = plotW, dashed = false)
                    axisTag(measurer, Fmt.num(livePrice, 1), Offset(plotW + 2f, ly - 10f), c.accent, c.accentFg)
                }

                cursor?.let { i ->
                    val cx = x(i)
                    drawLine(c.text.copy(alpha = 0.5f), Offset(cx, 0f), Offset(cx, size.height - 22f), strokeWidth = 1f)
                    val cy = y(candles[i].close)
                    hLine(cy, c.text.copy(alpha = 0.4f), right = plotW)
                    drawCircle(c.text, 5f, Offset(cx, cy))
                    axisTag(measurer, Fmt.num(candles[i].close, 1), Offset(plotW + 2f, cy - 10f), c.ink, c.inkFg)
                }
            }

            // Date labels along the bottom.
            listOf(0, candles.size / 2, candles.lastIndex).distinct().forEach { i ->
                val label = Fmt.shortDate(candles[i].time)
                val w = measurer.measure(label, smallStyle(c.muted)).size.width
                val lx = (x(i) - w / 2).coerceIn(0f, plotW - w)
                drawText(measurer, label, Offset(lx, size.height - 18f), smallStyle(c.muted))
            }
        }

        Spacer(Modifier.height(10.dp))
        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Range.entries.forEach { r -> Chip(r.label, r == range) { range = r } }
        }
        Spacer(Modifier.height(8.dp))
        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Chip(if (candlesMode) "Candles" else "Line", true) { candlesMode = !candlesMode }
            Chip("Averages", showSma && !vsNifty) { showSma = !showSma }
            Chip("Volume", showVolume && !vsNifty) { showVolume = !showVolume }
            Chip("Levels", showLevels && !vsNifty) { showLevels = !showLevels }
            Chip("Past signals", showSignals && !vsNifty) { showSignals = !showSignals }
            Chip("vs Nifty 50", vsNifty) { vsNifty = !vsNifty }
        }
        if (showSma && !vsNifty) {
            Spacer(Modifier.height(8.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                Legend("20-day", c.blue); Legend("50-day", c.warn); Legend("200-day", c.violet)
            }
        }
        if (showSignals && !vsNifty) {
            Spacer(Modifier.height(4.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                Legend("▲ target", c.up); Legend("▲ stop", c.down); Legend("▲ time up", c.muted); Legend("▲ open", c.accentText)
            }
        }
    }
}

private const val AXIS_W = 120f

private fun smallStyle(color: Color) = TextStyle(fontFamily = Mono, fontSize = 10.sp, color = color)

private fun DrawScope.gridAndAxis(
    bottom: Double,
    top: Double,
    y: (Double) -> Float,
    plotW: Float,
    measurer: TextMeasurer,
    grid: Color,
    text: Color,
    label: (Double) -> String,
) {
    repeat(5) { k ->
        val v = bottom + (top - bottom) * (k + 0.5) / 5
        val gy = y(v)
        drawLine(grid, Offset(0f, gy), Offset(plotW, gy), strokeWidth = 1f)
        drawText(measurer, label(v), Offset(plotW + 8f, gy - 8f), smallStyle(text))
    }
}

private fun DrawScope.tag(measurer: TextMeasurer, text: String, at: Offset, color: Color) {
    drawText(measurer, text, at, TextStyle(fontFamily = Mono, fontSize = 9.sp, color = color, fontWeight = FontWeight.Bold))
}

private fun DrawScope.axisTag(measurer: TextMeasurer, text: String, at: Offset, bg: Color, fg: Color) {
    val style = TextStyle(fontFamily = Mono, fontSize = 10.sp, color = fg, fontWeight = FontWeight.Bold)
    val layout = measurer.measure(text, style)
    drawRoundRect(bg, at, Size(layout.size.width + 10f, layout.size.height + 4f), androidx.compose.ui.geometry.CornerRadius(6f))
    drawText(layout, topLeft = Offset(at.x + 5f, at.y + 2f))
}

private fun DrawScope.drawComparison(
    candles: List<Candle>,
    nifty: Map<String, Double>,
    x: (Int) -> Float,
    h: Float,
    plotW: Float,
    measurer: TextMeasurer,
    stockColor: Color,
    niftyColor: Color,
    grid: Color,
    muted: Color,
) {
    val base = candles.first().close
    val stock = candles.map { it.close / base - 1 }
    val n0 = candles.firstNotNullOfOrNull { nifty[it.time] }
    val bench = candles.map { d -> n0?.let { b -> nifty[d.time]?.let { it / b - 1 } } }
    val all = stock + bench.filterNotNull()
    val lo = all.min()
    val hi = all.max()
    val pad = (hi - lo).coerceAtLeast(0.01) * 0.08
    val top = hi + pad
    val bottom = lo - pad
    fun y(v: Double) = ((top - v) / (top - bottom) * h).toFloat()
    gridAndAxis(bottom, top, ::y, plotW, measurer, grid, muted) { String.format(Locale.US, "%+.0f%%", it * 100) }
    drawLine(muted, Offset(0f, y(0.0)), Offset(plotW, y(0.0)), strokeWidth = 1.2f, pathEffect = dash)
    val bx = bench.indices.filter { bench[it] != null }
    if (bx.size > 1) drawPath(linePath(bx.map { x(it) }, bx.map { y(bench[it]!!) }), niftyColor, style = Stroke(2f))
    drawPath(linePath(stock.indices.map { x(it) }, stock.map { y(it) }), stockColor, style = Stroke(2.4f))
}

@Composable
private fun ReadoutItem(label: String, value: String, color: Color = TT.colors.text) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(label.uppercase(), style = MaterialTheme.typography.labelSmall, color = TT.colors.muted)
        Spacer(Modifier.padding(start = 4.dp))
        MonoText(value, size = 12, color = color, weight = FontWeight.SemiBold)
    }
}

@Composable
fun Legend(label: String, color: Color) {
    Text(label, style = MaterialTheme.typography.labelSmall, color = color)
}

fun compact(v: Double): String = when {
    v >= 1e7 -> String.format(Locale.US, "%.2f Cr", v / 1e7)
    v >= 1e5 -> String.format(Locale.US, "%.2f L", v / 1e5)
    v >= 1e3 -> String.format(Locale.US, "%.1f K", v / 1e3)
    else -> v.roundToInt().toString()
}

/** Running ₹ result of the replayed trades; drag to read any date. */
@Composable
fun EquityCurve(curve: List<Point>, modifier: Modifier = Modifier) {
    val c = TT.colors
    var cursor by remember(curve) { mutableStateOf<Int?>(null) }
    val measurer = rememberTextMeasurer()
    Column(modifier) {
        if (curve.isNotEmpty()) {
            val p = curve[cursor ?: curve.lastIndex]
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                MonoText(Fmt.date(p.time), size = 12, color = c.muted)
                Spacer(Modifier.weight(1f))
                MonoText(Fmt.signedMoney(p.value), size = 16, color = toneColor(p.value), weight = FontWeight.Bold)
            }
            Spacer(Modifier.height(8.dp))
        }
        Canvas(
            Modifier
                .fillMaxWidth()
                .height(200.dp)
                .semantics { contentDescription = "Running result of every replayed trade" }
                .pointerInput(curve) {
                    detectHorizontalDragGestures(
                        onDragStart = { o -> if (curve.size > 1) cursor = ((o.x / (size.width - AXIS_W)) * (curve.size - 1)).roundToInt().coerceIn(0, curve.lastIndex) },
                        onDragEnd = { },
                        onHorizontalDrag = { ch, _ ->
                            if (curve.size > 1) cursor = ((ch.position.x / (size.width - AXIS_W)) * (curve.size - 1)).roundToInt().coerceIn(0, curve.lastIndex)
                        },
                    )
                }
                .pointerInput(curve) { detectTapGestures { cursor = null } },
        ) {
            if (curve.size < 2) return@Canvas
            val plotW = size.width - AXIS_W
            val values = curve.map { it.value } + 0.0
            val lo = values.min()
            val hi = values.max()
            val pad = (hi - lo).coerceAtLeast(1.0) * 0.08
            val top = hi + pad
            val bottom = lo - pad
            fun y(v: Double) = ((top - v) / (top - bottom) * size.height).toFloat()
            fun x(i: Int) = i * plotW / (curve.size - 1)
            gridAndAxis(bottom, top, ::y, plotW, measurer, c.border, c.muted) { Fmt.signedMoney(it) }
            val zero = y(0.0)
            drawLine(c.muted, Offset(0f, zero), Offset(plotW, zero), strokeWidth = 1.2f, pathEffect = dash)
            val xs = curve.indices.map { x(it) }
            val ys = curve.map { y(it.value) }
            val fill = linePath(xs, ys).apply { lineTo(xs.last(), zero); lineTo(xs.first(), zero); close() }
            val last = curve.last().value
            drawPath(fill, (if (last >= 0) c.up else c.down).copy(alpha = 0.15f))
            drawPath(linePath(xs, ys), c.chart, style = Stroke(2.4f, cap = StrokeCap.Round))
            cursor?.let { i ->
                drawLine(c.text.copy(alpha = 0.5f), Offset(xs[i], 0f), Offset(xs[i], size.height), strokeWidth = 1f)
                drawCircle(c.accent, 7f, Offset(xs[i], ys[i]))
                drawCircle(c.chart, 7f, Offset(xs[i], ys[i]), style = Stroke(2f))
            }
        }
    }
}
