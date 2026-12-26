// Execute the static dashboard against a minimal DOM. No browser or npm install required.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const path = require("node:path");

for (const file of ["docs/index.html", "research/paper/final/Results.html"]) {
  const html = fs.readFileSync(path.join(__dirname, "..", file), "utf8");
  const code = html.match(/<script>([\s\S]+?)<\/script>/)[1];
  const fields = new Map();
  function getElementById(id) {
    if (!fields.has(id)) fields.set(id, {
      querySelector: () => ({}),
      addEventListener: (event, callback) => { if (event === "change") update = callback; }
    });
    return fields.get(id);
  }
  let update;
  const context = vm.createContext({ document: {getElementById} });
  vm.runInContext(code, context, { timeout: 2000 });
  let checks = 0;
  for (const c of ["roberta", "vader"])
  for (const t of ["news", "work", "game", "weather", "life", "art", "all"])
  for (const d of ["2026-12-19", "2026-12-20", "all"])
  for (const w of ["topic", "case"]) {
    for (const [id, value] of Object.entries({ c, t, d, w })) getElementById(id).value = value;
    update();
    const text = getElementById("scores").innerHTML;
    assert.doesNotMatch(text, /NaN|Infinity|undefined/);
    if (["weather", "life", "art"].includes(t)) {
      assert.equal(text, "");
      assert.match(getElementById("top").textContent, /No forecast cases/);
    } else {
      assert.equal((text.match(/<tr>/g) || []).length, 5);
      assert.match(text, /Timestral/);
    }
    if (c === "roberta" && t === "all" && d === "all") {
      assert.ok(text.includes(w === "case" ? "0.17068" : "0.19699"));
      assert.ok(getElementById("top").textContent.startsWith(w === "case" ? "Timestral" : "Ridge"));
    }
    checks++;
  }
  console.log(file, checks, "filter combinations passed");
}
