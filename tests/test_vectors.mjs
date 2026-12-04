import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import { validate } from "../validators/js/validator.js";
const here = dirname(fileURLToPath(import.meta.url));
const d = JSON.parse(readFileSync(join(here, "vectors.json"), "utf8"));
let bad = 0;
for (const c of d.cases) {
  const r = validate(c.text, c.sit, c.app, c.slot, c.tone, c.region, c.mode);
  if (r.ok !== c.expected_ok || r.reason !== c.expected_reason) { if (bad < 8) console.log("MISMATCH", JSON.stringify(c), JSON.stringify(r)); bad++; }
}
console.log(`${d.cases.length} cases, ${bad} mismatches`);
process.exit(bad ? 1 : 0);
