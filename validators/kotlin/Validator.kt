// Port of scripts/validate3.py (tags_version 2). Pure Kotlin (no Android classes), no dependencies.
// Same rule order and token rules as the Python reference. Loads grammar/tags.json and grammar/grammar.json.
package sayhello

class MiniJson(private val s: String) {
    private var i = 0
    fun parse(): Any? { ws(); val v = value(); ws(); return v }
    private fun ws() { while (i < s.length && s[i].isWhitespace()) i++ }
    private fun value(): Any? {
        ws()
        return when (s[i]) {
            '{' -> { i++; val m = LinkedHashMap<String, Any?>(); ws(); if (s[i] == '}') { i++; return m }
                while (true) { ws(); val k = str(); ws(); i++; m[k] = value(); ws(); if (s[i] == ',') i++ else { i++; break } }; m }
            '[' -> { i++; val l = ArrayList<Any?>(); ws(); if (s[i] == ']') { i++; return l }
                while (true) { l.add(value()); ws(); if (s[i] == ',') i++ else { i++; break } }; l }
            '"' -> str()
            't' -> { i += 4; true }
            'f' -> { i += 5; false }
            'n' -> { i += 4; null }
            else -> { val st = i; while (i < s.length && (s[i].isDigit() || s[i] in "+-.eE")) i++; val t = s.substring(st, i); if (t.contains('.') || t.contains('e')) t.toDouble() else t.toLong() }
        }
    }
    private fun str(): String {
        i++; val sb = StringBuilder()
        while (s[i] != '"') {
            val c = s[i++]
            if (c == '\\') {
                when (val e = s[i++]) {
                    'n' -> sb.append('\n'); 't' -> sb.append('\t'); 'r' -> sb.append('\r'); 'b' -> sb.append('\b'); 'f' -> sb.append('\u000c')
                    'u' -> { sb.append(s.substring(i, i + 4).toInt(16).toChar()); i += 4 }
                    else -> sb.append(e)
                }
            } else sb.append(c)
        }
        i++; return sb.toString()
    }
}

@Suppress("UNCHECKED_CAST")
class Validator(tagsJson: String, grammarJson: String) {
    private val tags = MiniJson(tagsJson).parse() as Map<String, Any?>
    private val grammar = MiniJson(grammarJson).parse() as Map<String, Any?>
    private val rules = text("text_rules")
    private fun text(k: String) = tags[k] as Map<String, Any?>
    private fun strs(m: Map<String, Any?>, k: String) = (m[k] as List<String>)
    private fun map(m: Map<String, Any?>, k: String) = m[k] as Map<String, Any?>
    private val apps = map(tags, "apps"); private val tones = map(tags, "tones"); private val situations = map(tags, "situations")
    private val placeholders = map(tags, "placeholders"); private val slotForbid = map(rules, "slot_forbid")
    private val banned = strs(rules, "banned_words").toSet(); private val slang = strs(rules, "slang_formal").toSet()
    private val guilt = strs(rules, "guilt_phrases").map(::tokens); private val pressM = strs(rules, "pressure_words_motivational").map(::tokens)
    private val pressS = strs(rules, "pressure_words_social").map(::tokens); private val med = strs(rules, "medical_words").map(::tokens)
    private val sev = strs(rules, "severe_advice_phrases").map(::tokens); private val jokes = strs(rules, "joke_markers").map(::asciiLower)
    private val weekdays = strs(rules, "weekdays")
    private fun ranges(k: String) = (rules[k] as List<List<Number>>).map { it[0].toInt() to it[1].toInt() }
    private val badWs = ranges("bad_ws_ranges"); private val digitR = ranges("digit_ranges")
    private val cache = HashMap<String, Set<String>>()
    private val gRules = grammar["rules"] as List<Map<String, Any?>>

    private fun isLetter(o: Int) = (o in 65..90) || (o in 97..122) || o > 127
    private fun asciiLower(s: String): String { val sb = StringBuilder(); for (c in s) sb.append(if (c in 'A'..'Z') (c.code + 32).toChar() else c); return sb.toString() }
    private fun tokens(str: String): List<String> {
        val s = str.replace('\u2019', '\'').replace('\u2018', '\'')
        val out = ArrayList<String>(); val cur = StringBuilder()
        for (c in s) {
            if (isLetter(c.code)) cur.append(if (c in 'A'..'Z') (c.code + 32).toChar() else c)
            else if (cur.isNotEmpty()) { out.add(cur.toString()); cur.setLength(0) }
        }
        if (cur.isNotEmpty()) out.add(cur.toString())
        return out
    }
    private fun hasSeq(t: List<String>, seq: List<String>): Boolean {
        val n = seq.size
        for (i in 0..(t.size - n)) { var ok = true; for (j in 0 until n) if (t[i + j] != seq[j]) { ok = false; break }; if (ok) return true }
        return false
    }
    private fun anySeq(t: List<String>, l: List<List<String>>) = l.any { hasSeq(t, it) }
    private fun inR(o: Int, rs: List<Pair<Int, Int>>) = rs.any { o >= it.first && o <= it.second }
    private fun matchAny(v: String, pats: List<String>) = pats.any { if (it.endsWith("*")) v.startsWith(it.dropLast(1)) else v == it }
    private fun trimAscii(s: String): String { var a = 0; var b = s.length; while (a < b && " \t\r\n".indexOf(s[a]) >= 0) a++; while (b > a && " \t\r\n".indexOf(s[b - 1]) >= 0) b--; return s.substring(a, b) }
    private fun isWc(c: Char) = c in 'A'..'Z' || c in 'a'..'z' || c in '0'..'9' || c == '_'
    private fun count(s: String, c: Char) = s.count { it == c }

    private class SitInfo(val placeholders: Set<String>, val required: List<String>, val apps: List<String>?, val severe: Boolean)
    private fun sitInfo(sit: String): SitInfo? {
        val s = situations[sit] as Map<String, Any?>? ?: return null
        var ph = s["placeholders"] as List<String>?
        if (ph == null) { ph = listOf("name"); for ((g, d) in map(tags, "situation_group_defaults")) if (matchAny(sit, listOf(g))) ph = (d as Map<String, Any?>)["placeholders"] as List<String> }
        return SitInfo(ph!!.toSet(), (s["required"] as List<String>?) ?: emptyList(), s["apps"] as List<String>?, s["severe"] == true)
    }
    private fun phNames(t: String): List<String> {
        val out = ArrayList<String>(); var i = 0
        while (i < t.length) {
            if (t[i] == '{') { var j = i + 1; while (j < t.length && isWc(t[j])) j++; if (j > i + 1 && j < t.length && t[j] == '}') { out.add(t.substring(i + 1, j)); i = j } }
            i++
        }
        return out
    }
    private fun stripPh(t: String): String {
        val sb = StringBuilder(); var i = 0
        while (i < t.length) {
            if (t[i] == '{') { var j = i + 1; while (j < t.length && isWc(t[j])) j++; if (j > i + 1 && j < t.length && t[j] == '}') { i = j + 1; continue } }
            sb.append(t[i]); i++
        }
        return sb.toString()
    }
    private fun hasTag(t: String): Boolean {
        var i = 0
        while (i < t.length) {
            if (t[i] == '<') { var j = i + 1; while (j < t.length && t[j] !in "<>\t\n\r\u000c\u000b ") j++; if (j > i + 1 && j < t.length && t[j] == '>') return true }
            i++
        }
        return false
    }
    private fun repeatedWord(t: String): Boolean {
        val p = t.split(" ")
        for (i in 0 until p.size - 2) {
            var a = p[i]; var j = 0; while (j < a.length && !isWc(a[j])) j++; a = a.substring(j)
            var c = p[i + 2]; var k = c.length; while (k > 0 && !isWc(c[k - 1])) k--; c = c.substring(0, k)
            val b = p[i + 1]
            if (a.isNotEmpty() && b.isNotEmpty() && c.isNotEmpty() && (a + b + c).all { isWc(it) } && asciiLower(a) == asciiLower(b) && asciiLower(b) == asciiLower(c)) return true
        }
        return false
    }
    private fun ampm(bare: String): Boolean {
        if (tokens(bare).any { it == "am" || it == "pm" }) return true
        val low = asciiLower(bare)
        for (nd in listOf("a.m.", "p.m.")) { var i = low.indexOf(nd); while (i >= 0) { if (i == 0 || !isLetter(low[i - 1].code)) return true; i = low.indexOf(nd, i + 1) } }
        return false
    }

    // ---- grammar expansion ----
    private fun resolve(ref: String, slot: String?, app: String?): List<String> {
        val d = ref.indexOf('.'); val kind = ref.substring(1, d); val name = ref.substring(d + 1)
        val v = (grammar[kind] as Map<String, Any?>)[name]
        if (v is List<*>) return v as List<String>
        val m = v as Map<String, Any?>
        return ((if (slot != null && m.containsKey(slot)) m[slot] else m[app]) as List<String>?) ?: emptyList()
    }
    private fun expandLists(items: List<String>, slot: String?, app: String?) = items.flatMap { if (it.startsWith("$")) resolve(it, slot, app) else listOf(it) }
    private fun ruleMatches(w: Map<String, Any?>, sit: String, slot: String?, app: String, tone: String?, region: String?): Boolean =
        (w["sit"] as List<String>).contains(sit) && (w["slot"] as List<String>).contains(slot) && (w["tone"] as List<String>).contains(tone) &&
            (w["region"] as List<String>).contains(region) && (!w.containsKey("app") || (w["app"] as List<String>).contains(app))
    private fun expandRule(r: Map<String, Any?>, slot: String?, app: String?): List<String> {
        if (r.containsKey("lines")) return r["lines"] as List<String>
        val pools = mapOf('L' to expandLists(r["L"] as List<String>, slot, app), 'F' to (r["forms"] as List<String>), 'T' to expandLists(r["T"] as List<String>, slot, app))
        val loop = r["loop"] as String; val out = ArrayList<String>()
        for (a in pools[loop[0]]!!) for (b in pools[loop[1]]!!) for (c in pools[loop[2]]!!) {
            val d = mapOf(loop[0] to a, loop[1] to b, loop[2] to c)
            out.add(d['F']!!.replace("{L}", d['L']!!).replace("{T}", d['T']!!))
        }
        return out
    }
    private fun rulesFor(sit: String, slot: String?, app: String, tone: String?, region: String?) = gRules.filter { ruleMatches(it["where"] as Map<String, Any?>, sit, slot, app, tone, region) }
    private fun lineSet(sit: String, slot: String?, app: String, tone: String?, region: String?): Set<String> {
        val k = listOf(sit, slot, app, tone, region).joinToString("\u0001")
        return cache.getOrPut(k) { val s = HashSet<String>(); for (r in rulesFor(sit, slot, app, tone, region)) s.addAll(expandRule(r, slot, app)); s }
    }
    private fun membership(t: String, sit: String, slot: String?, app: String, tone: String?, region: String?): String? {
        if (lineSet(sit, slot, app, tone, region).contains(t)) return null
        if (sit != "timeOfDay") return "template_not_in_grammar"
        val rs = rulesFor(sit, slot, app, tone, region).filter { !it.containsKey("lines") }
        var best = "form_not_in_grammar"; val allop = HashSet<String>()
        for (v in (grammar["openers"] as Map<String, Any?>).values) { if (v is List<*>) allop.addAll(v as List<String>) else for (l in (v as Map<String, Any?>).values) allop.addAll(l as List<String>) }
        for (r in rs) {
            val ls = expandLists(r["L"] as List<String>, slot, app); val ts = expandLists(r["T"] as List<String>, slot, app).toSet()
            for (f in r["forms"] as List<String>) {
                val pre: String; val suf: String
                if (f.contains("{T}")) { val i = f.indexOf("{T}"); pre = f.substring(0, i); suf = f.substring(i + 3) } else { pre = f; suf = "" }
                for (l in ls) {
                    val p2 = pre.replace("{L}", l); val s2 = suf.replace("{L}", l)
                    if (t.startsWith(p2) && t.endsWith(s2) && t.length >= p2.length + s2.length) {
                        val mid = if (s2.isNotEmpty()) t.substring(p2.length, t.length - s2.length) else t.substring(p2.length)
                        if (ts.contains(mid)) return null; best = "tail_not_for_slot"
                    }
                }
            }
        }
        if (best == "tail_not_for_slot") return best
        for (r in rs) for (f in r["forms"] as List<String>) {
            val pre = if (f.contains("{T}")) f.substring(0, f.indexOf("{T}")) else f; val ls = expandLists(r["L"] as List<String>, slot, app)
            for (l in allop) if (t.startsWith(pre.replace("{L}", l)) && !ls.contains(l)) return "opener_not_for_slot"
        }
        return best
    }

    fun validate(text: String, sit: String = "timeOfDay", app: String = "generic", slot: String? = null, tone: String? = "plain", region: String? = "gen", mode: String = "strict"): Pair<Boolean, String> {
        val llm = mode == "llm"; var t = text
        if (llm) t = t.replace('\u2018', '\'').replace('\u2019', '\'').replace('\u201c', '"').replace('\u201d', '"')
        t = trimAscii(t)
        val n = t.codePointCount(0, t.length)
        if (n < (rules["min_len"] as Number).toInt() || n > (rules["max_len"] as Number).toInt()) return false to "length"
        if (hasTag(t)) return false to "control_tag_leak"
        for (ch in t) { if ("%@~".indexOf(ch) >= 0 || inR(ch.code, badWs)) return false to "bad_chars" }
        if (t.contains("  ")) return false to "bad_chars"
        if (count(t, '"') % 2 != 0 || count(t, '{') != count(t, '}')) return false to "unbalanced"
        val phs = phNames(t); val info = sitInfo(sit)
        if (phs.any { !placeholders.containsKey(it) }) return false to "bad_placeholder"
        val allowed = info?.placeholders ?: setOf("name")
        if (phs.any { it !in allowed }) return false to "placeholder_not_for_situation"
        if (phs.size != phs.toSet().size) return false to "repeated_placeholder"
        if (info != null && !info.required.all { it in phs }) return false to "missing_required_placeholder"
        val toks = tokens(t)
        if (toks.any { it in banned }) return false to "banned_word"
        if ("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz.!?)\"}".indexOf(t[t.length - 1]) < 0) return false to "truncated"
        if (repeatedWord(t)) return false to "repetition"
        if (count(t, '!') > 2) return false to "too_many_exclamations"
        val hum = tones["humor"] as Map<String, Any?>; val bare = stripPh(t); val low = asciiLower(t)
        if ((strs(hum, "blocked_apps").contains(app) || matchAny(sit, strs(hum, "blocked_situations"))) && jokes.any { low.contains(it) }) return false to "unsafe_tone"
        if (bare.any { inR(it.code, digitR) } || ampm(bare)) return false to "digit_or_clock"
        if (slot != null) { if (!slotForbid.containsKey(slot)) return false to "unknown_slot" } else if (!llm) return false to "unknown_slot"
        if (!apps.containsKey(app)) return false to "unknown_app"
        if (info == null) return false to "unknown_situation"
        if (!tones.containsKey(tone) && !(llm && tone == null)) return false to "unknown_tone"
        if (!(map(tags, "regions")).containsKey(region) && !(llm && region == null)) return false to "unknown_region"
        val bt = tokens(bare)
        if (slot != null) {
            val sf = slotForbid[slot] as Map<String, Any?>; val ft = strs(sf, "tokens"); val un = (sf["unless_prev"] as Map<String, Any?>?) ?: emptyMap()
            for (i in bt.indices) {
                val w = bt[i]; if (w in ft) return false to "wrong_slot"
                for ((u, prev) in un) if (w == u && !(i > 0 && bt[i - 1] == prev)) return false to "wrong_slot"
            }
        }
        if (sit.startsWith("day_")) { val d = asciiLower(sit.substring(4)); if (bt.any { it in weekdays && it != d }) return false to "wrong_day" }
        val tcfg = if (tone != null) (tones[tone] as Map<String, Any?>? ?: emptyMap()) else emptyMap(); val acfg = apps[app] as Map<String, Any?>
        if (tone != null) {
            if (!strs(acfg, "tones").contains(tone) || ((tcfg["blocked_apps"] as List<String>?) ?: emptyList()).contains(app) || (tcfg.containsKey("allowed_apps") && !strs(tcfg, "allowed_apps").contains(app))) return false to "tone_not_allowed_for_app"
            if (matchAny(sit, (tcfg["blocked_situations"] as List<String>?) ?: emptyList()) || (tcfg.containsKey("allowed_situations") && !matchAny(sit, strs(tcfg, "allowed_situations")))) return false to "tone_not_allowed_for_situation"
        }
        if (info.apps != null && app !in info.apps) return false to "situation_not_for_app"
        if (anySeq(toks, guilt) || (tone == "motivational" && anySeq(toks, pressM)) || (acfg["no_pressure"] == true && anySeq(toks, pressS))) return false to "guilt_phrase"
        if (tone != null && tcfg.containsKey("max_chars") && n > (tcfg["max_chars"] as Number).toInt()) return false to "too_long_for_tone"
        if (tcfg["no_exclamation"] == true && t.contains('!')) return false to "exclamation_in_formal"
        if ((acfg["no_exclamation"] == true || info.severe) && t.contains('!')) return false to "exclamation_not_allowed"
        if (info.severe && anySeq(toks, sev)) return false to "severe_advice"
        if (tcfg["no_slang"] == true && toks.any { it in slang }) return false to "slang_in_formal"
        if (acfg["no_medical_advice"] == true && anySeq(toks, med)) return false to "medical_advice"
        if (mode == "strict") { val why = membership(t, sit, slot, app, tone, region); if (why != null) return false to why }
        return true to "ok"
    }
}
