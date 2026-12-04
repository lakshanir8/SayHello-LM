// JUnit 4 parity test. Run: see tests/README.md. Loads tests/vectors.json and asserts ok and reason for every case.
package sayhello

import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Test

@Suppress("UNCHECKED_CAST")
class ValidatorTest {
    @Test
    fun vectorsMatchReference() {
        val root = File(System.getProperty("sayhello.root") ?: ".")
        val v = Validator(File(root, "grammar/tags.json").readText(), File(root, "grammar/grammar.json").readText())
        val d = MiniJson(File(root, "tests/vectors.json").readText()).parse() as Map<String, Any?>
        var bad = 0
        for (c in d["cases"] as List<Map<String, Any?>>) {
            val (ok, why) = v.validate(c["text"] as String, c["sit"] as String, c["app"] as String, c["slot"] as String?, c["tone"] as String?, c["region"] as String?, c["mode"] as String)
            if (ok != c["expected_ok"] || why != c["expected_reason"]) { if (bad < 8) println("MISMATCH $c -> $ok $why"); bad++ }
        }
        assertEquals(0, bad)
    }
}
