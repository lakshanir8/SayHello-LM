package sayhello.weather
// JVM test runner (kotlinc Weather.kt WeatherMain.kt). Prints FAIL lines and exits 1 on failure.
class MemStore : Store { var v: String? = null; override fun get() = v; override fun put(v: String) { this.v = v } }
class FakeHttp(var body: String?) : Http { var calls = 0; var lastUrl = ""; override fun get(url: String, timeoutMs: Int): String? { calls++; lastUrl = url; return body } }
var fails = 0
fun check(n: String, c: Boolean) { if (!c) { fails++; println("FAIL $n") } else println("ok $n") }
fun main() {
    val s = MemStore(); val h = FakeHttp("{\"tag\":\"rain\"}"); val t0 = 1_000_000_000L
    check("fetch", Weather.getWeatherTag(13.0827, 80.2707, "https://p", s, h, t0) == "rain")
    check("rounded url", h.lastUrl == "https://p/weather?lat=13.1&lon=80.3")
    check("fresh cache no call", Weather.getWeatherTag(13.0, 80.0, "https://p", s, h, t0 + 44 * 60_000) == "rain" && h.calls == 1)
    h.body = null
    check("stale on failure", Weather.getWeatherTag(13.0, 80.0, "https://p", s, h, t0 + 2 * 3_600_000) == "rain")
    check("too old -> null", Weather.getWeatherTag(13.0, 80.0, "https://p", s, h, t0 + 4 * 3_600_000) == null)
    check("cachedTag stale ok", Weather.cachedTag(s, t0 + 2 * 3_600_000) == "rain")
    check("cachedTag expired", Weather.cachedTag(s, t0 + 4 * 3_600_000) == null)
    h.body = "{\"tag\":null}"; check("null tag", Weather.getWeatherTag(1.0, 1.0, "https://p", s, h, t0 + 5 * 3_600_000) == null)
    check("severe plain", Weather.greeting("storm", 0.5) == Greeting("weather_storm", "plain"))
    check("severe chance", Weather.greeting("storm", 0.7) == null)
    check("normal chance", Weather.greeting("rain", 0.3) == Greeting("weather_rain", null) && Weather.greeting("rain", 0.4) == null)
    check("null tag no greeting", Weather.greeting(null, 0.0) == null)
    if (fails > 0) { println("$fails failed"); System.exit(1) } else println("all passed")
}
