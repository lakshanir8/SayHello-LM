package sayhello.weather

// Client logic. Network and storage are injected so this runs on JVM tests and Android alike.
// Never put a provider key here. Call your own proxy only.
interface Store { fun get(): String?; fun put(v: String) }
interface Http { fun get(url: String, timeoutMs: Int): String? } // null on any failure or non-2xx

data class Greeting(val situation: String, val tone: String?)

object Weather {
    const val FRESH_MS = 45L * 60_000
    const val STALE_MS = 3L * 3_600_000
    const val TIMEOUT_MS = 3000
    val SEVERE = setOf("storm", "heatwave", "smoggy")
    const val CHANCE_NORMAL = 0.33
    const val CHANCE_SEVERE = 0.6

    fun roundCoord(v: Double): Double = Math.round(v * 10.0) / 10.0

    private fun read(store: Store, now: Long): Triple<String?, Boolean, Boolean>? { // tag, fresh, usable
        val raw = store.get() ?: return null
        val i = raw.indexOf('|'); if (i < 0) return null
        val at = raw.substring(0, i).toLongOrNull() ?: return null
        val tag = raw.substring(i + 1).ifEmpty { null }
        val age = now - at
        return Triple(tag, age <= FRESH_MS, age <= STALE_MS)
    }

    fun cachedTag(store: Store, now: Long): String? { val c = read(store, now); return if (c != null && c.third) c.first else null }

    fun getWeatherTag(lat: Double, lon: Double, proxyUrl: String, store: Store, http: Http, now: Long): String? {
        val c = read(store, now)
        if (c != null && c.second) return c.first
        val url = "$proxyUrl/weather?lat=${roundCoord(lat)}&lon=${roundCoord(lon)}"
        val body = try { http.get(url, TIMEOUT_MS) } catch (e: Exception) { null }
        if (body != null) {
            val m = Regex("\"tag\"\\s*:\\s*(null|\"([a-z]+)\")").find(body)
            if (m != null) { val tag = m.groupValues[2].ifEmpty { null }; store.put("$now|${tag ?: ""}"); return tag }
        }
        return if (c != null && c.third) c.first else null
    }

    fun greeting(tag: String?, roll: Double): Greeting? {
        if (tag == null) return null
        val severe = tag in SEVERE
        if (!(roll < (if (severe) CHANCE_SEVERE else CHANCE_NORMAL))) return null
        return Greeting("weather_$tag", if (severe) "plain" else null)
    }
}
