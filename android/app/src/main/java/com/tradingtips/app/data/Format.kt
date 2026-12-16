package com.tradingtips.app.data

import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.util.Locale
import kotlin.math.abs
import kotlin.math.floor

/** Formatting that matches the website (Indian grouping, ₹, signed %). */
object Fmt {
    fun money(v: Double?, decimals: Int = 2): String = if (v == null || v.isNaN()) "—" else "₹" + group(v, decimals)

    fun num(v: Double?, decimals: Int = 2): String = if (v == null || v.isNaN()) "—" else group(v, decimals)

    /** Indian digit grouping (1,23,456.50), done by hand so it doesn't depend on the device's locale data. */
    fun group(v: Double, decimals: Int): String {
        val fixed = String.format(Locale.US, "%.${decimals}f", abs(v))
        val whole = fixed.substringBefore('.')
        val frac = fixed.substringAfter('.', "")
        val grouped = if (whole.length <= 3) whole else {
            val head = whole.dropLast(3)
            head.reversed().chunked(2).joinToString(",").reversed() + "," + whole.takeLast(3)
        }
        val sign = if (v < 0 && fixed.any { it in '1'..'9' }) "-" else ""
        return sign + grouped + if (frac.isNotEmpty()) ".$frac" else ""
    }

    fun pct(v: Double?, decimals: Int = 1, signed: Boolean = true): String {
        if (v == null || v.isNaN()) return "—"
        val s = String.format(Locale.US, "%.${decimals}f%%", v * 100)
        return if (signed && v > 0) "+$s" else s
    }

    fun signedMoney(v: Double?, decimals: Int = 0): String {
        if (v == null || v.isNaN()) return "—"
        val sign = if (v > 0) "+" else if (v < 0) "−" else ""
        return sign + money(abs(v), decimals)
    }

    fun times(v: Double?): String = if (v == null || v.isNaN()) "—" else String.format(Locale.US, "%.1f×", v)

    /** ₹ crore, the usual way Indian market caps are quoted. */
    fun crore(v: Double?): String {
        if (v == null || v.isNaN()) return "—"
        val cr = v / 1e7
        return if (cr >= 1e5) String.format(Locale.US, "₹%.2f lakh cr", cr / 1e5) else "₹" + num(cr, 0) + " cr"
    }

    fun date(iso: String?): String {
        if (iso.isNullOrBlank()) return "—"
        return runCatching {
            LocalDate.parse(iso.take(10)).format(DateTimeFormatter.ofPattern("d MMM yyyy", Locale.ENGLISH))
        }.getOrDefault(iso)
    }

    fun shortDate(iso: String?): String {
        if (iso.isNullOrBlank()) return "—"
        return runCatching {
            LocalDate.parse(iso.take(10)).format(DateTimeFormatter.ofPattern("d MMM", Locale.ENGLISH))
        }.getOrDefault(iso)
    }

    /** "2026-12-16T14:45:00+05:30" or "14:45" → "14:45". */
    fun time(iso: String?): String {
        if (iso.isNullOrBlank()) return "—"
        val t = iso.substringAfter('T', iso)
        return t.take(5)
    }
}

/** Shares to buy so that a stop-loss hit costs [riskPct] of [capital]; mirrors the website's sizer. */
data class Sizing(
    val shares: Int,
    val invested: Double,
    val loss: Double,
    val target: Double,
    val gain: Double,
    val capped: Boolean,
)

fun positionSize(capital: Double, riskPct: Double, entry: Double, stop: Double, reward: Double = 3.0): Sizing? {
    if (capital <= 0 || riskPct <= 0 || entry <= 0 || stop <= 0 || stop >= entry) return null
    val perShare = entry - stop
    val byRisk = floor(capital * riskPct / 100 / perShare).toInt()
    val byCash = floor(capital / entry).toInt()
    val shares = minOf(byRisk, byCash)
    val target = entry + perShare * reward
    return Sizing(
        shares = shares,
        invested = shares * entry,
        loss = shares * perShare,
        target = target,
        gain = shares * (target - entry),
        capped = byCash < byRisk,
    )
}
