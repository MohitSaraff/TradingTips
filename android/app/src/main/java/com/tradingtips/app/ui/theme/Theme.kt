package com.tradingtips.app.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color

/** The website's paper-and-ink palette (see web/static/style.css). */
@Immutable
data class Palette(
    val bg: Color,
    val surface: Color,
    val surface2: Color,
    val text: Color,
    val muted: Color,
    val border: Color,
    val ink: Color,
    val inkFg: Color,
    val accent: Color,
    val accentFg: Color,
    val accentText: Color,
    val chart: Color,
    val up: Color,
    val down: Color,
    val warn: Color,
    val blue: Color,
    val violet: Color,
    val dark: Boolean,
)

val LightPalette = Palette(
    bg = Color(0xFFEFECE4), surface = Color(0xFFF8F6F0), surface2 = Color(0xFFE6E2D7),
    text = Color(0xFF121210), muted = Color(0xFF6E6A60), border = Color(0xFFD3CEC1),
    ink = Color(0xFF121210), inkFg = Color(0xFFEFECE4),
    accent = Color(0xFFC8F03C), accentFg = Color(0xFF121210), accentText = Color(0xFF3D6B00),
    chart = Color(0xFF121210), up = Color(0xFF17804A), down = Color(0xFFE2462C), warn = Color(0xFFC27A00),
    blue = Color(0xFF4357FF), violet = Color(0xFF8A5CFF), dark = false,
)

val DarkPalette = Palette(
    bg = Color(0xFF121210), surface = Color(0xFF1B1B18), surface2 = Color(0xFF262622),
    text = Color(0xFFEFECE4), muted = Color(0xFF9A968B), border = Color(0xFF34332E),
    ink = Color(0xFFEFECE4), inkFg = Color(0xFF121210),
    accent = Color(0xFFC8F03C), accentFg = Color(0xFF121210), accentText = Color(0xFFC8F03C),
    chart = Color(0xFFEFECE4), up = Color(0xFF3DD68C), down = Color(0xFFFF6B4F), warn = Color(0xFFF2B84B),
    blue = Color(0xFF7C8CFF), violet = Color(0xFFB194FF), dark = true,
)

val LocalPalette = staticCompositionLocalOf { LightPalette }

object TT {
    val colors: Palette @Composable get() = LocalPalette.current
}

@Composable
fun TradingTipsTheme(dark: Boolean, content: @Composable () -> Unit) {
    val p = if (dark) DarkPalette else LightPalette
    val scheme = if (dark) {
        darkColorScheme(
            primary = p.accent, onPrimary = p.accentFg, background = p.bg, onBackground = p.text,
            surface = p.surface, onSurface = p.text, surfaceVariant = p.surface2, onSurfaceVariant = p.muted,
            outline = p.border, outlineVariant = p.border, secondaryContainer = p.accent, onSecondaryContainer = p.accentFg,
            surfaceContainer = p.surface, surfaceContainerHigh = p.surface2, error = p.down,
        )
    } else {
        lightColorScheme(
            primary = p.ink, onPrimary = p.inkFg, background = p.bg, onBackground = p.text,
            surface = p.surface, onSurface = p.text, surfaceVariant = p.surface2, onSurfaceVariant = p.muted,
            outline = p.border, outlineVariant = p.border, secondaryContainer = p.accent, onSecondaryContainer = p.accentFg,
            surfaceContainer = p.surface, surfaceContainerHigh = p.surface2, error = p.down,
        )
    }
    CompositionLocalProvider(LocalPalette provides p) {
        MaterialTheme(colorScheme = scheme, typography = AppTypography, content = content)
    }
}
