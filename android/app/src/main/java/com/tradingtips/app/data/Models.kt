package com.tradingtips.app.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class Status(
    @SerialName("daily_date") val dailyDate: String? = null,
    @SerialName("live_session") val liveSession: String? = null,
    @SerialName("live_time") val liveTime: String? = null,
    @SerialName("market_open") val marketOpen: Boolean = false,
)

@Serializable
data class MarketLive(val price: Double? = null, val time: String? = null, val change: Double? = null)

@Serializable
data class Market(
    val available: Boolean = false,
    val date: String? = null,
    val close: Double? = null,
    val change: Double? = null,
    val sma50: Double? = null,
    val up: Boolean? = null,
    @SerialName("change_1m") val change1m: Double? = null,
    val live: MarketLive? = null,
)

@Serializable
data class Progress(
    val live: Boolean = false,
    val price: Double? = null,
    val time: String? = null,
    val change: Double? = null,
    val position: Double? = null,
    val status: String? = null,
)

@Serializable
data class Setup(
    val rank: Int = 0,
    val ticker: String = "",
    val symbol: String = "",
    val kind: String = "",
    val label: String = "",
    val date: String = "",
    val close: Double = 0.0,
    val stop: Double = 0.0,
    val target: Double = 0.0,
    val resistance: Double? = null,
    val support: Double? = null,
    @SerialName("volume_ratio") val volumeRatio: Double? = null,
    @SerialName("risk_pct") val riskPct: Double? = null,
    @SerialName("reward_pct") val rewardPct: Double? = null,
    @SerialName("reward_to_risk") val rewardToRisk: Double? = null,
    @SerialName("max_hold_days") val maxHoldDays: Int? = null,
    val reason: String = "",
    val news: List<String> = emptyList(),
    val top: Boolean = false,
    val progress: Progress? = null,
)

@Serializable
data class Scan(
    val date: String? = null,
    @SerialName("market_up") val marketUp: Boolean = false,
    val stocks: Int = 0,
    val setups: List<Setup> = emptyList(),
    val counts: Map<String, Int> = emptyMap(),
)

@Serializable
data class ReplayRow(
    val setup: String = "",
    val label: String = "",
    val trades: Int = 0,
    @SerialName("hit_target") val hitTarget: Double? = null,
    @SerialName("hit_stop") val hitStop: Double? = null,
    @SerialName("time_up") val timeUp: Double? = null,
    @SerialName("made_money") val madeMoney: Double? = null,
    @SerialName("avg_return") val avgReturn: Double? = null,
    val best: Double? = null,
    val worst: Double? = null,
    @SerialName("avg_days") val avgDays: Double? = null,
    val rupees: Double? = null,
    @SerialName("still_open") val stillOpen: Int? = null,
)

/** A stock measured against its levels on today's delayed price. */
@Serializable
data class LiveRow(
    val symbol: String = "",
    val universe: String? = null,
    val close: Double? = null,
    val resistance: Double? = null,
    @SerialName("next_resistance") val nextResistance: Double? = null,
    val support: Double? = null,
    val price: Double? = null,
    val time: String? = null,
    val change: Double? = null,
    @SerialName("prev_close") val prevClose: Double? = null,
    @SerialName("day_high") val dayHigh: Double? = null,
    @SerialName("day_low") val dayLow: Double? = null,
    @SerialName("volume_pace") val volumePace: Double? = null,
    @SerialName("above_resistance") val aboveResistance: Double? = null,
    @SerialName("heavy_volume") val heavyVolume: Boolean = false,
)

@Serializable
data class Overview(
    val status: Status = Status(),
    val market: Market = Market(),
    val scan: Scan = Scan(),
    val replay: List<ReplayRow> = emptyList(),
    val breakouts: List<LiveRow> = emptyList(),
)

@Serializable
data class LiveScan(
    val status: Status = Status(),
    val crossing: List<LiveRow> = emptyList(),
    val approaching: List<LiveRow> = emptyList(),
)

@Serializable
data class Quote(
    val live: Boolean = false,
    val price: Double? = null,
    val time: String? = null,
    val change: Double? = null,
    @SerialName("prev_close") val prevClose: Double? = null,
    @SerialName("day_open") val dayOpen: Double? = null,
    @SerialName("day_high") val dayHigh: Double? = null,
    @SerialName("day_low") val dayLow: Double? = null,
    @SerialName("volume_pace") val volumePace: Double? = null,
    @SerialName("above_resistance") val aboveResistance: Double? = null,
)

@Serializable
data class Snapshot(
    val date: String = "",
    val close: Double = 0.0,
    @SerialName("prev_close") val prevClose: Double? = null,
    val change: Double? = null,
    @SerialName("change_1w") val change1w: Double? = null,
    @SerialName("change_1m") val change1m: Double? = null,
    @SerialName("change_3m") val change3m: Double? = null,
    @SerialName("change_1y") val change1y: Double? = null,
    @SerialName("high_52w") val high52w: Double? = null,
    @SerialName("low_52w") val low52w: Double? = null,
    @SerialName("from_high") val fromHigh: Double? = null,
    val sma20: Double? = null,
    val sma50: Double? = null,
    val sma200: Double? = null,
    val uptrend: Boolean = false,
    val rsi: Double? = null,
    val volume: Double? = null,
    @SerialName("usual_volume") val usualVolume: Double? = null,
    @SerialName("volume_ratio") val volumeRatio: Double? = null,
    val resistance: Double? = null,
    val support: Double? = null,
    @SerialName("next_resistance") val nextResistance: Double? = null,
    @SerialName("to_resistance") val toResistance: Double? = null,
    val universe: String? = null,
)

@Serializable
data class ScreenerRow(
    val ticker: String = "",
    val symbol: String = "",
    val close: Double = 0.0,
    val change: Double? = null,
    @SerialName("change_1m") val change1m: Double? = null,
    @SerialName("change_3m") val change3m: Double? = null,
    @SerialName("from_high") val fromHigh: Double? = null,
    val uptrend: Boolean = false,
    val rsi: Double? = null,
    @SerialName("volume_ratio") val volumeRatio: Double? = null,
    @SerialName("to_resistance") val toResistance: Double? = null,
    val universe: String? = null,
    val setup: String? = null,
    val name: String? = null,
    val sector: String? = null,
    val pe: Double? = null,
    @SerialName("market_cap") val marketCap: Double? = null,
    val live: Quote = Quote(),
)

@Serializable
data class Screener(val status: Status = Status(), val rows: List<ScreenerRow> = emptyList())

@Serializable
data class Candle(val time: String, val open: Double, val high: Double, val low: Double, val close: Double)

@Serializable
data class Bar(val time: String, val value: Double, val up: Boolean = true)

@Serializable
data class Point(val time: String, val value: Double)

@Serializable
data class Chart(
    val candles: List<Candle> = emptyList(),
    val volume: List<Bar> = emptyList(),
    val sma20: List<Point> = emptyList(),
    val sma50: List<Point> = emptyList(),
    val sma200: List<Point> = emptyList(),
)

@Serializable
data class Trade(
    val ticker: String = "",
    val symbol: String = "",
    val setup: String = "",
    val label: String = "",
    @SerialName("signal_date") val signalDate: String = "",
    @SerialName("entry_date") val entryDate: String = "",
    val entry: Double = 0.0,
    val stop: Double = 0.0,
    val target: Double = 0.0,
    @SerialName("exit_date") val exitDate: String? = null,
    val exit: Double? = null,
    val outcome: String = "",
    @SerialName("days_held") val daysHeld: Int? = null,
    @SerialName("return") val ret: Double? = null,
    val rupees: Double? = null,
)

@Serializable
data class Fundamentals(
    val name: String? = null,
    val sector: String? = null,
    val industry: String? = null,
    val pe: Double? = null,
    @SerialName("market_cap") val marketCap: Double? = null,
    @SerialName("debt_to_equity") val debtToEquity: Double? = null,
    val roe: Double? = null,
    val summary: String? = null,
)

@Serializable
data class Stock(
    val status: Status = Status(),
    val ticker: String = "",
    val symbol: String = "",
    val snapshot: Snapshot = Snapshot(),
    val live: Quote = Quote(),
    val setup: Setup? = null,
    val progress: Progress? = null,
    val chart: Chart = Chart(),
    val benchmark: List<Point> = emptyList(),
    val trades: List<Trade> = emptyList(),
    val fundamentals: Fundamentals = Fundamentals(),
    val news: List<String> = emptyList(),
)

@Serializable
data class Candles(val candles: List<Candle> = emptyList())

@Serializable
data class TrackRecord(
    val status: Status = Status(),
    val start: String? = null,
    val end: String? = null,
    val stocks: Int = 0,
    val stake: Double = 10000.0,
    val summary: List<ReplayRow> = emptyList(),
    val curve: List<Point> = emptyList(),
    val trades: List<Trade> = emptyList(),
)

@Serializable
data class Candidate(
    val ticker: String = "",
    val symbol: String = "",
    val price: Double? = null,
    @SerialName("price_date") val priceDate: String? = null,
    val screens: List<String> = emptyList(),
    val reasons: List<String> = emptyList(),
    val news: List<String> = emptyList(),
    val page: Boolean = false,
    val fundamentals: Fundamentals = Fundamentals(),
)

@Serializable
data class LongTerm(
    val status: Status = Status(),
    val date: String? = null,
    val screens: List<String> = emptyList(),
    @SerialName("min_screens_passed") val minScreensPassed: Int? = null,
    val candidates: List<Candidate> = emptyList(),
)
