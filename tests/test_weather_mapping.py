"""Weather mapping tests (no network). Runs the Node mapping on every fixture and checks the tags exist."""
import json, subprocess, pathlib, unittest
R = pathlib.Path(__file__).resolve().parent.parent
EXP = json.loads((R / "weather/tests/expected.json").read_text())
TAGS = json.loads((R / "grammar/tags.json").read_text())["situations"]
PRECEDENCE = ["storm","heatwave","snow","smoggy","rain","drizzle","fog","windy","hot","cold","humid","pleasant","clear","cloudy"]

class T(unittest.TestCase):
    def test_fixture_count_per_provider(self):
        for p in ("openmeteo", "metno", "weatherapi", "openweathermap"):
            self.assertGreaterEqual(sum(1 for k in EXP if k.startswith(p + "/")), 6, p)
    def test_expected_tags_are_real_situations(self):
        for tag in set(EXP.values()):
            self.assertIn("weather_" + tag, TAGS, tag)
    def test_precedence_tags_exist(self):
        for t in PRECEDENCE:
            self.assertIn("weather_" + t, TAGS)
    def test_node_mapping_matches_expected(self):
        for k, want in EXP.items():
            prov = k.split("/")[0]
            out = subprocess.run(["node", str(R / "weather/server/mapping.js"), prov, str(R / "weather/fixtures" / (k + ".json"))],
                                 capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(json.loads(out), want, k)
    def test_fixtures_have_no_keys(self):
        for f in (R / "weather/fixtures").rglob("*.json"):
            self.assertNotRegex(f.read_text(), r"(?i)api[_-]?key|appid")
    def test_severe_tags_marked_severe_in_registry(self):
        sit = json.loads((R / "grammar/tags.json").read_text())["situations"]
        cfg = json.loads((R / "weather/config.example.json").read_text())
        for t in cfg["severeTags"]:
            self.assertTrue(sit["weather_" + t].get("severe"), t)
if __name__ == "__main__": unittest.main()
