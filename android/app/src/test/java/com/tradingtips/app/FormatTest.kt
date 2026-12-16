package com.tradingtips.app

import com.tradingtips.app.data.Fmt
import com.tradingtips.app.data.positionSize
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class FormatTest {
    @Test
    fun indianGrouping() {
        assertEquals("₹1,23,456.50", Fmt.money(123456.5))
        assertEquals("+2.1%", Fmt.pct(0.021))
        assertEquals("-0.9%", Fmt.pct(-0.009))
        assertEquals("—", Fmt.pct(null))
    }

    @Test
    fun times() {
        assertEquals("14:45", Fmt.time("2026-12-16T14:45:00+05:30"))
        assertEquals("14:45", Fmt.time("14:45"))
        assertEquals("16 Dec 2026", Fmt.date("2026-12-16"))
    }

    @Test
    fun sizingMatchesWebsite() {
        // ₹1,00,000 capital, 1% risk, entry 1000, stop 960: risk ₹40 a share → 25 shares
        val s = positionSize(100_000.0, 1.0, 1000.0, 960.0)!!
        assertEquals(25, s.shares)
        assertEquals(1000.0, s.loss, 1e-9)
        assertEquals(1120.0, s.target, 1e-9)
        assertEquals(3000.0, s.gain, 1e-9)
    }

    @Test
    fun sizingCappedByCash() {
        val s = positionSize(10_000.0, 5.0, 1000.0, 999.0)!!
        assertEquals(10, s.shares)
    }

    @Test
    fun sizingRejectsStopAboveEntry() {
        assertNull(positionSize(100_000.0, 1.0, 960.0, 1000.0))
    }
}
