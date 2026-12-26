// Verify each standalone dashboard with the published scorecard and a minimal DOM.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const path = require("node:path");
const read = f => fs.readFileSync(path.join(__dirname, "..", f), "utf8");
const audit = read("research/paper/final/extension_audit.csv").trim().split(/\r?\n/)
  .filter(s => s.startsWith("main,")).map(s => s.split(","));
assert.equal(audit.length, 96);
function close(actual, expected) {
  assert.ok(Math.abs(actual - Number(expected)) < 1e-12, actual + " differs from " + expected);
}

for (const file of ["docs/index.html", "research/paper/final/Results.html"]) {
  const html = read(file);
  const code = html.match(/<script>([\s\S]+?)<\/script>/)[1];
  const elements = new Map();
  for (const [, id] of html.matchAll(/\bid="([\w-]+)"/g)) {
    elements.set(id, { clientWidth: 580, style: {}, querySelectorAll: () => [] });
  }
  const field = id => {
    assert.ok(elements.has(id), "Missing element " + id);
    return elements.get(id);
  };
  const set = values => {
    for (const [id, value] of Object.entries(values)) field(id).value = value;
  };
  const location = { hash: "#forecast" };
  const document = { getElementById: field, querySelectorAll: () => [] };
  set({ c: "roberta", t: "news", d: "all", m: "0", w: "case", mapMode: "samples" });
  const context = vm.createContext({ document, location, window: {}, innerWidth: 1280 });
  const app = vm.runInContext(code + "\n({render,selected,pair,windows,DATA," +
    "change(k,v){budget=k;mode=v;render()}})", context, { timeout: 2000 });
  const valid = (...ids) => {
    for (const id of ids) assert.doesNotMatch(field(id).innerHTML, /NaN|Infinity|undefined/);
  };
  for (const r of audit) {
    const [, t, day, c, method, n, mae6, mae12, delta, pct,,, rmse6, rmse12, wins, ties, losses] = r;
    const rows = app.selected(c, t, day === "all" ? day : day.slice(-2));
    const index = ["timestral", "chronos2", "ridge", "last_value"].indexOf(method);
    assert.equal(rows.length, +n);
    const p = app.pair(rows, index, "case");
    [p.a.mae, p.b.mae, p.diff, 100 * p.gain, p.a.rmse, p.b.rmse, p.wins, p.ties, p.losses]
      .forEach((v, i) => close(v, [mae6, mae12, delta, pct, rmse6, rmse12, wins, ties, losses][i]));
  }
  let checks = 0;
  for (const c of ["roberta", "vader"]) {
    for (const t of Object.keys(app.DATA.coverage)) {
      assert.deepEqual(Array.from(app.selected(c, t, "all"), r => r[2]+24), Array.from(app.windows(t)).slice(1));
      for (const d of ["19", "20", "all"]) {
        const n = app.selected(c,t,d).length;
        for (const m of ["0", "1", "2", "3"]) {
          set({ c, t, d, m });
          for (const budget of [6, 12]) for (const mode of ["series", "error"]) {
            app.change(budget, mode);
            assert.equal(field("empty").hidden, n > 0);
            if (n) {
              valid("stats", "plot", "errors", "paired", "ranks", "records", "scatter", "diagnostics");
              assert.equal((field("records").innerHTML.match(/<tr>/g) || []).length, n+1);
              const marks = mode === "series" ? /<circle/g : /<rect/g;
              assert.equal((field("plot").innerHTML.match(marks) || []).length, n*(mode === "series" ? 2 : 1));
            }
            checks++;
          }
        }
      }
    }
  }
  location.hash = "#compare";
  for (const c of ["roberta", "vader"]) for (const d of ["19", "20", "all"]) for (const w of ["topic", "case"]) {
    set({ c, d, w });
    app.render();
    valid("scores", "byDay", "heat", "barCompare");
    if (c === "roberta" && d === "all") {
      assert.ok(field("scores").innerHTML.includes(w === "case" ? "0.17068" : "0.19699"));
      assert.ok(field("scope").textContent.startsWith(w === "case" ? "Timestral" : "Ridge"));
    }
    checks++;
  }
  location.hash = "#coverage";
  app.render();
  assert.equal((field("map").innerHTML.match(/class="tested"/g) || []).length, 84);
  set({ mapMode: "delay" });
  app.render();
  assert.equal((field("map").innerHTML.match(/class="gap"/g) || []).length, 288);
  valid("variants", "coverageTable", "coverageStats");
  location.hash = "#methods";
  app.render();
  valid("benchmark");
  console.log(file, checks, "filter combinations and", audit.length, "audit rows passed");
}
