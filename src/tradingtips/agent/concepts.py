"""A rotating beginner curriculum for the "concept of the day" section."""

from __future__ import annotations

from datetime import date

# (title, short explanation used when no LLM is available)
CONCEPTS: list[tuple[str, str]] = [
    (
        "What a share is",
        "A share is a small slice of ownership in a company. If the company grows its profits, "
        "the slice usually becomes more valuable; if it struggles, the slice loses value.",
    ),
    (
        "NSE, BSE and the Nifty 50",
        "NSE and BSE are India's two main stock exchanges. The Nifty 50 is an index tracking 50 "
        "of the largest NSE companies and is the usual yardstick for 'the market'.",
    ),
    (
        "Market capitalisation",
        "Market cap = share price x number of shares. It tells you how big a company is. Large "
        "caps tend to be steadier; small caps can grow faster but swing more.",
    ),
    (
        "P/E ratio",
        "Price-to-earnings = share price / earnings per share. A P/E of 20 means you pay ₹20 for "
        "every ₹1 of yearly profit. Compare it with peers in the same sector, not across sectors.",
    ),
    (
        "Return on equity (ROE)",
        "ROE = net profit / shareholders' equity. It shows how efficiently a company turns "
        "owners' money into profit. Consistently above ~15% is generally considered healthy.",
    ),
    (
        "Debt-to-equity",
        "Debt-to-equity compares what a company owes with what its owners have put in. High debt "
        "magnifies gains in good times and losses in bad times.",
    ),
    (
        "Revenue vs profit growth",
        "Revenue is total sales; profit is what is left after costs. Growing revenue with "
        "shrinking profit can mean the company is buying growth at a loss.",
    ),
    (
        "Moving averages (SMA)",
        "A simple moving average is the average closing price over the last N days. A price above "
        "its 200-day SMA suggests a long-term uptrend; below it suggests a downtrend.",
    ),
    (
        "RSI (Relative Strength Index)",
        "RSI measures recent momentum on a 0-100 scale. Below 30 is called 'oversold' and above "
        "70 'overbought', but a stock can stay oversold for a long time while it keeps falling.",
    ),
    (
        "Volatility and risk",
        "Volatility is how much a price swings. Higher expected return almost always comes with "
        "bigger swings. Only invest money you will not need for several years.",
    ),
    (
        "Diversification",
        "Spreading money across many companies and sectors means one bad pick cannot sink you. "
        "A Nifty 50 index fund is instant diversification.",
    ),
    (
        "Benchmarks and beating the market",
        "A stock pick is only 'good' if it beats what you would have earned in a simple index "
        "fund. That is why this project tracks every suggestion against the Nifty 50.",
    ),
    (
        "Paper trading",
        "Paper trading means recording pretend trades to test an idea without risking money. "
        "Judge a strategy over many trades and months, not a few lucky days.",
    ),
    (
        "Index funds and SIPs",
        "An index fund simply buys every stock in an index. A SIP invests a fixed amount every "
        "month. For most beginners this is the core holding; stock picking is optional.",
    ),
    (
        "Dividends",
        "A dividend is a share of profit paid out in cash. Dividend yield = yearly dividend / "
        "share price. A very high yield can be a warning that the price has collapsed.",
    ),
    (
        "Stop-loss and position sizing",
        "Position sizing is deciding how much to put in one stock; many investors cap it at 5% of "
        "their portfolio. A stop-loss is a pre-decided price at which you accept you were wrong.",
    ),
    (
        "Brokerage, STT and taxes",
        "Every trade costs brokerage, Securities Transaction Tax and other charges, and profits "
        "are taxed (short-term gains more than long-term). Frequent trading erodes returns.",
    ),
    (
        "Value traps",
        "A stock that looks cheap on P/E can be cheap for a good reason: falling profits, heavy "
        "debt or a dying business. Cheap is not the same as good value.",
    ),
    (
        "Behavioural biases",
        "FOMO, panic selling and holding losers hoping to 'get back to even' cost investors more "
        "than bad analysis. Write down why you bought something before you buy it.",
    ),
    (
        "Reading news critically",
        "Headlines are written to grab attention and prices often move before you read them. Ask "
        "whether the news changes the company's long-term earnings, or only the mood.",
    ),
]


def concept_of_the_day(today: date | None = None) -> tuple[str, str]:
    """Pick a concept deterministically so the curriculum advances one topic per day."""
    today = today or date.today()
    return CONCEPTS[today.toordinal() % len(CONCEPTS)]
