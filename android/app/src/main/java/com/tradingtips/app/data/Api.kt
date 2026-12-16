package com.tradingtips.app.data

import com.tradingtips.app.BuildConfig
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.IOException
import java.net.URLEncoder
import java.util.concurrent.TimeUnit

/** Thrown with a message that can be shown to the user as-is. */
class ApiException(message: String, val warmingUp: Boolean = false) : Exception(message)

/** Reads the website's JSON APIs, so the app shows exactly what the site shows. */
object Api {
    private val json = Json { ignoreUnknownKeys = true; coerceInputValues = true; explicitNulls = false }
    private val client = OkHttpClient.Builder()
        .connectTimeout(30, TimeUnit.SECONDS)
        .readTimeout(90, TimeUnit.SECONDS)
        .build()

    val baseUrl: String = BuildConfig.API_BASE_URL.trimEnd('/')

    private suspend fun get(path: String): String = withContext(Dispatchers.IO) {
        val request = Request.Builder().url(baseUrl + path).header("Accept", "application/json").build()
        try {
            client.newCall(request).execute().use { response ->
                val body = response.body?.string().orEmpty()
                when {
                    response.isSuccessful -> body
                    // Render's free plan sleeps; on wake-up the site first downloads prices.
                    response.code == 503 || response.code == 502 -> throw ApiException(
                        detail(body) ?: "The server is waking up and loading market data. This can take a minute.",
                        warmingUp = true,
                    )
                    else -> throw ApiException(detail(body) ?: "The server answered ${response.code}.")
                }
            }
        } catch (e: IOException) {
            throw ApiException("Couldn't reach the server. Check your connection; if the server was asleep it can take a minute to wake.", warmingUp = true)
        }
    }

    private fun detail(body: String): String? = runCatching {
        json.parseToJsonElement(body).jsonObject["detail"]?.jsonPrimitive?.content
    }.getOrNull()

    private fun enc(s: String) = URLEncoder.encode(s, "UTF-8")

    suspend fun overview(): Overview = json.decodeFromString(get("/api/overview"))
    suspend fun live(): LiveScan = json.decodeFromString(get("/api/live"))
    suspend fun screener(): Screener = json.decodeFromString(get("/api/screener"))
    suspend fun stock(symbol: String): Stock = json.decodeFromString(get("/api/stock/${enc(symbol)}"))
    suspend fun chart(symbol: String, days: Int): Candles =
        json.decodeFromString(get("/api/chart/${enc(symbol)}?days=$days"))
    suspend fun trackRecord(months: Int): TrackRecord = json.decodeFromString(get("/api/track-record?months=$months"))
    suspend fun longTerm(): LongTerm = json.decodeFromString(get("/api/long-term"))
}
