package com.tradingtips.app.data

import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/** Holds one API response, its error, and whether a pull-to-refresh is running. */
class Loader<T>(private val scope: CoroutineScope, private val fetch: suspend () -> T) {
    var data by mutableStateOf<T?>(null)
        private set
    var error by mutableStateOf<ApiException?>(null)
        private set
    var refreshing by mutableStateOf(false)
        private set
    private val mutex = Mutex()

    suspend fun load() = mutex.withLock {
        try {
            data = fetch()
            error = null
        } catch (e: CancellationException) {
            throw e
        } catch (e: ApiException) {
            error = e
        } catch (e: Exception) {
            error = ApiException("Something went wrong reading the data: ${e.message ?: e.javaClass.simpleName}")
        }
    }

    fun refresh() {
        scope.launch {
            refreshing = true
            try { load() } finally { refreshing = false }
        }
    }
}

/**
 * Loads [fetch] once per [keys], retries every 8 s while the server is waking up, and reloads every
 * [everyMs] while [auto] says the data is live (the website refreshes once a minute too).
 */
@Composable
fun <T> rememberLoader(
    vararg keys: Any?,
    everyMs: Long = 60_000,
    auto: (T) -> Boolean = { false },
    fetch: suspend () -> T,
): Loader<T> {
    val scope = rememberCoroutineScope()
    val loader = remember(*keys) { Loader(scope, fetch) }
    LaunchedEffect(loader) {
        if (loader.data == null) loader.load()
        while (isActive) {
            val current = loader.data
            when {
                loader.error?.warmingUp == true -> { delay(8_000); loader.load() }
                current != null && auto(current) -> { delay(everyMs); loader.load() }
                else -> { delay(IDLE_RELOAD_MS); loader.load() }
            }
        }
    }
    return loader
}

/** Closed-market data is re-checked this often, so an open screen notices the next session. */
private const val IDLE_RELOAD_MS = 5 * 60_000L

/** Small shared caches so moving between tabs doesn't refetch large lists. */
object Cache {
    private var screener: Pair<Long, Screener>? = null

    suspend fun screener(maxAgeMs: Long = 60_000): Screener {
        val now = System.currentTimeMillis()
        screener?.let { (at, value) -> if (now - at < maxAgeMs) return value }
        return Api.screener().also { screener = now to it }
    }
}
