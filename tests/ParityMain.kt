package sayhello

import java.io.File

@Suppress("UNCHECKED_CAST")
fun main(args: Array<String>) {
    val root = File(if (args.isNotEmpty()) args[0] else ".")
    val v = Validator(File(root, "grammar/tags.json").readText(), File(root, "grammar/grammar.json").readText())
    val d = MiniJson(File(root, "tests/vectors.json").readText()).parse() as Map<String, Any?>
    var bad = 0; val cs = d["cases"] as List<Map<String, Any?>>
    for (c in cs) {
        val (ok, why) = v.validate(c["text"] as String, c["sit"] as String, c["app"] as String, c["slot"] as String?, c["tone"] as String?, c["region"] as String?, c["mode"] as String)
        if (ok != c["expected_ok"] || why != c["expected_reason"]) { if (bad < 8) println("MISMATCH $c -> $ok $why"); bad++ }
    }
    println("${cs.size} cases, $bad mismatches")
    System.exit(if (bad == 0) 0 else 1)
}
