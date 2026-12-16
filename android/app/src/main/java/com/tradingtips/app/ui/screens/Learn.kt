package com.tradingtips.app.ui.screens

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import com.tradingtips.app.data.Api
import com.tradingtips.app.ui.components.Bullet
import com.tradingtips.app.ui.components.DISCLAIMER
import com.tradingtips.app.ui.components.Eyebrow
import com.tradingtips.app.ui.components.Headline
import com.tradingtips.app.ui.components.KvRow
import com.tradingtips.app.ui.components.MonoText
import com.tradingtips.app.ui.components.Panel
import com.tradingtips.app.ui.components.SectionHead
import com.tradingtips.app.ui.theme.TT

private val STEPS = listOf(
    "Check the market." to "The rules only look for setups when the Nifty 50 is above its 50-day average. Most stocks fall when the market falls.",
    "Check the stock's trend." to "The price must be above its 50-day average, and the 50-day above the 200-day. That is an uptrend.",
    "Find the levels." to "Resistance is the highest high of the last 20 days; support is the lowest low. Prices often pause at these levels.",
    "Wait for a trigger." to "A breakout closes above resistance on at least 1.5× usual volume. A near breakout sits within 2% under resistance after a quiet, narrow range. A pullback dips to the 20-day average and then closes above the previous day's high.",
    "Plan the exit before entering." to "The stop-loss goes just below support (or 1.5× the average daily range). The target is 3× the risk above entry. If neither is hit in 20 trading days, the trade ends.",
)

private val CONCEPTS = listOf(
    "What a share is" to "A share is a small slice of ownership in a company. If the company grows its profits, the slice usually becomes more valuable; if it struggles, the slice loses value.",
    "NSE, BSE and the Nifty 50" to "NSE and BSE are India's two main stock exchanges. The Nifty 50 is an index tracking 50 of the largest NSE companies and is the usual yardstick for 'the market'.",
    "Market capitalisation" to "Market cap = share price x number of shares. It tells you how big a company is. Large caps tend to be steadier; small caps can grow faster but swing more.",
    "P/E ratio" to "Price-to-earnings = share price / earnings per share. A P/E of 20 means you pay ₹20 for every ₹1 of yearly profit. Compare it with peers in the same sector, not across sectors.",
    "Return on equity (ROE)" to "ROE = net profit / shareholders' equity. It shows how efficiently a company turns owners' money into profit. Consistently above ~15% is generally considered healthy.",
    "Debt-to-equity" to "Debt-to-equity compares what a company owes with what its owners have put in. High debt magnifies gains in good times and losses in bad times.",
    "Revenue vs profit growth" to "Revenue is total sales; profit is what is left after costs. Growing revenue with shrinking profit can mean the company is buying growth at a loss.",
    "Moving averages (SMA)" to "A simple moving average is the average closing price over the last N days. A price above its 200-day SMA suggests a long-term uptrend; below it suggests a downtrend.",
    "RSI (Relative Strength Index)" to "RSI measures recent momentum on a 0-100 scale. Below 30 is called 'oversold' and above 70 'overbought', but a stock can stay oversold for a long time while it keeps falling.",
    "Volatility and risk" to "Volatility is how much a price swings. Higher expected return almost always comes with bigger swings. Only invest money you will not need for several years.",
    "Diversification" to "Spreading money across many companies and sectors means one bad pick cannot sink you. A Nifty 50 index fund is instant diversification.",
    "Benchmarks and beating the market" to "A stock pick is only 'good' if it beats what you would have earned in a simple index fund. That is why this project tracks every suggestion against the Nifty 50.",
    "Paper trading" to "Paper trading means recording pretend trades to test an idea without risking money. Judge a strategy over many trades and months, not a few lucky days.",
    "Index funds and SIPs" to "An index fund simply buys every stock in an index. A SIP invests a fixed amount every month. For most beginners this is the core holding; stock picking is optional.",
    "Dividends" to "A dividend is a share of profit paid out in cash. Dividend yield = yearly dividend / share price. A very high yield can be a warning that the price has collapsed.",
    "Stop-loss and position sizing" to "Position sizing is deciding how much to put in one stock; many investors cap it at 5% of their portfolio. A stop-loss is a pre-decided price at which you accept you were wrong.",
    "Brokerage, STT and taxes" to "Every trade costs brokerage, Securities Transaction Tax and other charges, and profits are taxed (short-term gains more than long-term). Frequent trading erodes returns.",
    "Value traps" to "A stock that looks cheap on P/E can be cheap for a good reason: falling profits, heavy debt or a dying business. Cheap is not the same as good value.",
    "Behavioural biases" to "FOMO, panic selling and holding losers hoping to 'get back to even' cost investors more than bad analysis. Write down why you bought something before you buy it.",
    "Reading news critically" to "Headlines are written to grab attention and prices often move before you read them. Ask whether the news changes the company's long-term earnings, or only the mood.",
)

@Composable
fun LearnScreen() {
    val c = TT.colors
    LazyColumn(contentPadding = ScreenPadding) {
        item {
            Eyebrow("Learn · plain language", Modifier.padding(top = 12.dp))
            Spacer(Modifier.height(12.dp))
            Headline("Learn", large = true)
            Spacer(Modifier.height(12.dp))
            Text("The ideas behind every number in this app, in plain language.", style = MaterialTheme.typography.bodyLarge, color = c.muted)
            SectionHead("01", "How a swing setup works")
            STEPS.forEachIndexed { i, (title, text) ->
                Row(Modifier.padding(vertical = 8.dp)) {
                    MonoText("%02d".format(i + 1), size = 13, color = c.accentText)
                    Spacer(Modifier.width(14.dp))
                    Column {
                        Text(title, style = MaterialTheme.typography.titleSmall, color = c.text)
                        Text(text, style = MaterialTheme.typography.bodyMedium, color = c.muted)
                    }
                }
            }
            SectionHead("02", "Why most setups fail and it can still add up")
            Text(
                "With a 3:1 target, a trade loses 1 unit at the stop and gains 3 at the target. Four trades with one winner " +
                    "break even before costs. In the replays, only a small share of setups reach the target and many hit the " +
                    "stop; most of the result comes from trades that end at the time limit. Check the track record before trusting any rule.",
                style = MaterialTheme.typography.bodyMedium,
                color = c.muted,
            )
            SectionHead("03", "Position-size calculator")
            Panel(padding = 16.dp) { Sizer(entry = 1000.0, stop = 960.0) }
            SectionHead("04", "Glossary", trailing = "${CONCEPTS.size} TERMS")
        }
        itemsIndexed(CONCEPTS) { _, (name, text) -> Concept(name, text) }
        footer()
    }
}

@Composable
private fun Concept(name: String, text: String) {
    val c = TT.colors
    var open by rememberSaveable(name) { mutableStateOf(false) }
    Column(Modifier.fillMaxWidth().clickable(role = Role.Button) { open = !open }.padding(vertical = 12.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(name, style = MaterialTheme.typography.titleSmall, color = c.text, modifier = Modifier.weight(1f))
            MonoText(if (open) "−" else "+", size = 18, color = c.muted)
        }
        if (open) {
            Spacer(Modifier.height(6.dp))
            Text(text, style = MaterialTheme.typography.bodyMedium, color = c.muted)
        }
    }
}

@Composable
fun AboutScreen() {
    val c = TT.colors
    val uri = LocalUriHandler.current
    LazyColumn(contentPadding = ScreenPadding) {
        item {
            Eyebrow("About", Modifier.padding(top = 12.dp))
            Spacer(Modifier.height(12.dp))
            Headline("About", "TradingTips", large = true)
            Spacer(Modifier.height(12.dp))
            Text(
                "An educational research tool for people learning how swing traders read Indian stocks.",
                style = MaterialTheme.typography.bodyLarge,
                color = c.muted,
            )
            SectionHead("01", "What it does")
            Bullet("Scans the Nifty 50 and Nifty Midcap 150 after each close with fixed, published rules.")
            Bullet("Shows delayed prices during market hours (about 15 minutes behind) against the levels from the last close.")
            Bullet("Replays every past signal, so you can see how often the rules worked.")
            SectionHead("02", "What it does not do")
            Bullet("It does not know your finances, goals or risk tolerance, and it does not give personal advice.")
            Bullet("It does not predict prices. The rules react to moves that have already happened.")
            Bullet("It does not use AI to pick stocks, and it never places orders.")
            SectionHead("03", "The rules in use")
            KvRow("Stocks", "Nifty 50, Midcap 150")
            KvRow("Market filter", "Nifty > 50-day avg")
            KvRow("Setups", "3 kinds")
            KvRow("Reward to risk", "3 : 1")
            KvRow("Stop-loss distance", "1.5% to 8%")
            KvRow("Time limit", "20 trading days")
            KvRow("Costs in replays", "0.25% per trade")
            KvRow("Replay stake", "₹10,000 per trade")
            SectionHead("04", "Data")
            Text(
                "Prices, company figures and headlines come from Yahoo Finance and can be late, missing or wrong. " +
                    "Always check a price with your broker before acting on it. The app reads the same data as the website.",
                style = MaterialTheme.typography.bodyMedium,
                color = c.muted,
            )
            Spacer(Modifier.height(8.dp))
            Text(
                "Open the website ↗",
                style = MaterialTheme.typography.labelLarge,
                color = c.accentText,
                modifier = Modifier.padding(vertical = 8.dp).clickableNoRipple { uri.openUri(Api.baseUrl) },
            )
            SectionHead("05", "Important")
            Text(DISCLAIMER, style = MaterialTheme.typography.bodyMedium, color = c.text)
            Spacer(Modifier.height(16.dp))
            Text("Fonts: Instrument Serif, Manrope and JetBrains Mono, under the SIL Open Font License.", style = MaterialTheme.typography.bodySmall, color = c.muted)
            Spacer(Modifier.height(24.dp))
        }
    }
}

@Composable
fun ThemeIcon(color: androidx.compose.ui.graphics.Color, size: androidx.compose.ui.unit.Dp = 20.dp) {
    androidx.compose.foundation.Canvas(Modifier.size(size)) {
        val inset = 1.5f
        drawCircle(color, this.size.minDimension / 2 - inset, style = androidx.compose.ui.graphics.drawscope.Stroke(3f))
        drawArc(
            color, 90f, 180f, true,
            topLeft = androidx.compose.ui.geometry.Offset(inset, inset),
            size = androidx.compose.ui.geometry.Size(this.size.width - 2 * inset, this.size.height - 2 * inset),
        )
    }
}

@Composable
fun MoreScreen(onOpen: (String) -> Unit, dark: Boolean, onToggleTheme: () -> Unit) {
    val c = TT.colors
    LazyColumn(contentPadding = ScreenPadding) {
        item {
            Eyebrow("More", Modifier.padding(top = 12.dp))
            Spacer(Modifier.height(12.dp))
            Headline("Everything", "else", large = true)
            Spacer(Modifier.height(18.dp))
            listOf(
                Triple("longterm", "Long-term screen", "Weekly · companies to research, not daily tips"),
                Triple("learn", "Learn", "How setups work, a position-size calculator and a glossary"),
                Triple("about", "About & rules", "What the app does and doesn't do, and where the data comes from"),
            ).forEachIndexed { i, (route, title, note) ->
                Panel(Modifier.padding(bottom = 10.dp), onClick = { onOpen(route) }) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        MonoText("%02d".format(i + 6), size = 12, color = c.muted)
                        Spacer(Modifier.width(14.dp))
                        Column(Modifier.weight(1f)) {
                            Text(title, style = MaterialTheme.typography.headlineSmall, color = c.text)
                            Text(note, style = MaterialTheme.typography.bodySmall, color = c.muted)
                        }
                        MonoText("→", size = 18)
                    }
                }
            }
            Panel(onClick = onToggleTheme) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text("Appearance", style = MaterialTheme.typography.headlineSmall, color = c.text)
                        Text(if (dark) "Dark · ink" else "Light · paper", style = MaterialTheme.typography.bodySmall, color = c.muted)
                    }
                    ThemeIcon(c.text)
                }
            }
        }
        footer()
    }
}
