package com.tradingtips.app

import android.content.Context
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.basicMarquee
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.navigation.NavHostController
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.tradingtips.app.data.Api
import com.tradingtips.app.data.Fmt
import com.tradingtips.app.data.Overview
import com.tradingtips.app.data.rememberLoader
import com.tradingtips.app.ui.components.DISCLAIMER
import com.tradingtips.app.ui.screens.AboutScreen
import com.tradingtips.app.ui.screens.DashboardScreen
import com.tradingtips.app.ui.screens.LearnScreen
import com.tradingtips.app.ui.screens.LiveScreen
import com.tradingtips.app.ui.screens.LongTermScreen
import com.tradingtips.app.ui.screens.MoreScreen
import com.tradingtips.app.ui.screens.ScreenerScreen
import com.tradingtips.app.ui.screens.StockScreen
import com.tradingtips.app.ui.screens.TrackScreen
import com.tradingtips.app.ui.screens.ThemeIcon
import com.tradingtips.app.ui.theme.Mono
import com.tradingtips.app.ui.theme.Serif
import com.tradingtips.app.ui.theme.TT
import com.tradingtips.app.ui.theme.TradingTipsTheme
import androidx.compose.foundation.isSystemInDarkTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            val prefs = remember { getSharedPreferences("tradingtips", Context.MODE_PRIVATE) }
            val system = isSystemInDarkTheme()
            var dark by remember { mutableStateOf(if (prefs.contains("dark")) prefs.getBoolean("dark", false) else system) }
            val barStyle = if (dark) SystemBarStyle.dark(android.graphics.Color.TRANSPARENT)
            else SystemBarStyle.light(android.graphics.Color.TRANSPARENT, android.graphics.Color.TRANSPARENT)
            enableEdgeToEdge(statusBarStyle = barStyle, navigationBarStyle = barStyle)
            TradingTipsTheme(dark) {
                App(dark) {
                    dark = !dark
                    prefs.edit().putBoolean("dark", dark).apply()
                }
            }
        }
    }
}

private data class Tab(val route: String, val number: String, val label: String)

private val TABS = listOf(
    Tab("today", "01", "Today"),
    Tab("live", "02", "Live"),
    Tab("screener", "03", "Screener"),
    Tab("record", "04", "Record"),
    Tab("more", "05", "More"),
)

private val TITLES = mapOf("longterm" to "Long-term", "learn" to "Learn", "about" to "About", "search" to "Search")

@Composable
private fun App(dark: Boolean, onToggleTheme: () -> Unit) {
    val c = TT.colors
    val nav = rememberNavController()
    val entry by nav.currentBackStackEntryAsState()
    val route = entry?.destination?.route ?: "today"
    val topLevel = TABS.any { it.route == route }
    val overview = rememberLoader("overview", auto = { o: Overview -> o.status.marketOpen }) { Api.overview() }
    val context = LocalContext.current
    val prefs = remember { context.getSharedPreferences("tradingtips", Context.MODE_PRIVATE) }
    var acknowledged by remember { mutableStateOf(prefs.getBoolean("acknowledged", false)) }

    fun openStock(symbol: String) = nav.navigate("stock/$symbol")

    Scaffold(
        containerColor = c.bg,
        topBar = {
            Column(Modifier.background(c.bg).windowInsetsPadding(WindowInsets.statusBars)) {
                TopBar(
                    title = when {
                        topLevel -> null
                        route.startsWith("stock") -> entry?.arguments?.getString("symbol")
                        else -> TITLES[route]
                    },
                    dark = dark,
                    onBack = { nav.popBackStack() },
                    onSearch = { nav.navigate("search") },
                    onToggleTheme = onToggleTheme,
                )
                Ticker(overview.data)
            }
        },
        bottomBar = { if (topLevel) BottomBar(route, nav) },
    ) { padding ->
        Box(Modifier.padding(padding).fillMaxSize()) {
            NavHost(nav, startDestination = "today") {
                composable("today") { DashboardScreen(overview, ::openStock) { r -> nav.navigateTab(r) } }
                composable("live") { LiveScreen(::openStock) }
                composable("screener") { ScreenerScreen(::openStock) }
                composable("search") { ScreenerScreen(::openStock, focusSearch = true) }
                composable("record") { TrackScreen(::openStock) }
                composable("more") { MoreScreen({ nav.navigate(it) }, dark, onToggleTheme) }
                composable("longterm") { LongTermScreen(::openStock) }
                composable("learn") { LearnScreen() }
                composable("about") { AboutScreen() }
                composable("stock/{symbol}", arguments = listOf(navArgument("symbol") { type = NavType.StringType })) {
                    StockScreen(it.arguments?.getString("symbol").orEmpty())
                }
            }
        }
    }

    if (!acknowledged) {
        AlertDialog(
            onDismissRequest = {},
            containerColor = c.surface,
            title = { Text("Before you start", style = MaterialTheme.typography.headlineMedium, color = c.text) },
            text = {
                Text(
                    "TradingTips is for learning. Prices are about 15 minutes delayed and come from free public data that can be wrong.\n\n$DISCLAIMER",
                    style = MaterialTheme.typography.bodyMedium,
                    color = c.muted,
                )
            },
            confirmButton = {
                TextButton(onClick = {
                    acknowledged = true
                    prefs.edit().putBoolean("acknowledged", true).apply()
                }) { Text("I understand", color = c.text, fontWeight = FontWeight.Bold) }
            },
        )
    }
}

private fun NavHostController.navigateTab(route: String) {
    if (route == "today") {
        navigate("today") {
            popUpTo("today") { saveState = true }
            launchSingleTop = true
        }
        return
    }
    navigate(route) {
        popUpTo("today") { saveState = true }
        launchSingleTop = true
        restoreState = true
    }
}

@Composable
private fun TopBar(title: String?, dark: Boolean, onBack: () -> Unit, onSearch: () -> Unit, onToggleTheme: () -> Unit) {
    val c = TT.colors
    Row(Modifier.fillMaxWidth().height(56.dp).padding(horizontal = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        if (title != null) {
            IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back", tint = c.text) }
            Text(title, style = MaterialTheme.typography.headlineSmall, color = c.text, modifier = Modifier.weight(1f))
        } else {
            Spacer(Modifier.width(12.dp))
            Box(Modifier.size(18.dp).clip(CircleShape).background(c.ink), contentAlignment = Alignment.Center) {
                Box(Modifier.size(7.dp).clip(CircleShape).background(c.accent))
            }
            Spacer(Modifier.width(8.dp))
            Text(
                buildAnnotatedString {
                    withStyle(SpanStyle(fontWeight = FontWeight.ExtraBold)) { append("Trading") }
                    withStyle(SpanStyle(fontFamily = Serif, fontStyle = FontStyle.Italic, fontSize = 24.sp)) { append("Tips") }
                },
                style = MaterialTheme.typography.titleLarge,
                color = c.text,
                modifier = Modifier.weight(1f),
            )
        }
        IconButton(onClick = onSearch) { Icon(Icons.Default.Search, contentDescription = "Search stocks", tint = c.text) }
        IconButton(onClick = onToggleTheme, modifier = Modifier.semantics { contentDescription = if (dark) "Switch to light theme" else "Switch to dark theme" }) {
            ThemeIcon(c.text)
        }
    }
}

/** Scrolling strip of delayed prices, like the website's ticker. */
@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun Ticker(d: Overview?) {
    val c = TT.colors
    if (d == null || !d.market.available) return
    val st = d.status
    val live = st.liveSession != null && st.liveSession > (st.dailyDate ?: "")
    val nifty = d.market.live?.price ?: d.market.close
    val niftyChange = d.market.live?.change ?: d.market.change
    val text = buildAnnotatedString {
        withStyle(SpanStyle(color = c.accent)) {
            append(if (live) "DELAYED · ${Fmt.time(st.liveTime)} IST" else "CLOSE · ${Fmt.shortDate(st.dailyDate).uppercase()}")
        }
        append("     NIFTY 50  ${Fmt.num(nifty)}  ")
        withStyle(SpanStyle(color = if ((niftyChange ?: 0.0) >= 0) c.accent else c.down)) { append(Fmt.pct(niftyChange)) }
        d.scan.setups.forEach { s ->
            val p = s.progress?.takeIf { it.live }
            val ch = p?.change
            append("     ${s.symbol}  ${Fmt.num(p?.price ?: s.close)}  ")
            if (ch != null) withStyle(SpanStyle(color = if (ch >= 0) c.accent else c.down)) { append(Fmt.pct(ch)) }
            else withStyle(SpanStyle(color = c.inkFg.copy(alpha = 0.6f))) { append(s.label.uppercase()) }
        }
        append("     ")
    }
    Text(
        text,
        fontFamily = Mono,
        fontSize = 11.sp,
        fontWeight = FontWeight.Medium,
        color = c.inkFg,
        maxLines = 1,
        modifier = Modifier
            .fillMaxWidth()
            .background(c.ink)
            .padding(vertical = 7.dp)
            .basicMarquee(iterations = Int.MAX_VALUE, velocity = 40.dp)
            .semantics { contentDescription = "Delayed prices" },
    )
}

@Composable
private fun BottomBar(route: String, nav: NavHostController) {
    val c = TT.colors
    Column(Modifier.background(c.bg).windowInsetsPadding(WindowInsets.navigationBars)) {
        Box(Modifier.fillMaxWidth().height(1.dp).background(c.border))
        Row(
            Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            TABS.forEach { tab ->
                val active = tab.route == route
                Column(
                    Modifier
                        .weight(1f)
                        .clip(CircleShape)
                        .background(if (active) c.ink else c.bg)
                        .clickable(role = Role.Tab) { nav.navigateTab(tab.route) }
                        .semantics { selected = active }
                        .padding(vertical = 7.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Text(tab.number, fontFamily = Mono, fontSize = 10.sp, color = if (!active) c.muted else if (c.dark) c.inkFg.copy(alpha = 0.6f) else c.accent)
                    Text(
                        tab.label,
                        style = MaterialTheme.typography.labelLarge.copy(fontSize = 12.sp),
                        color = if (active) c.inkFg else c.text,
                        maxLines = 1,
                    )
                }
            }
        }
    }
}
