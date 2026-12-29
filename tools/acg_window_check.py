"""Check the interactive evidence against every recorded pair under offline Chromium."""

from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

import acg_ending_report as endings
import acg_sharing as analysis
import acg_sharing_explorer as explorer
import acg_sharing_report as report
import acg_sharing_times as times
import acg_streams_margin_audit as independent
from acg_browser_worker import CHROME, secure_network
from acg_report_io import require

CHECK = r"""() => {
  const get = id => document.getElementById(id);
  const change = (el,i)=>{el.selectedIndex=i;el.dispatchEvent(new Event("change"));};
  const groups = [];
  const all = [];
  for (let h=0;h<get("panel").length;h++) {
    change(get("panel"),h);
    const guide=get("guide");
    const repeat=h===2 && guide.length===4;
    if(guide.disabled!==(h===0 || (h===2 && !repeat))||guide.length!==(h===1?3:repeat?4:1))
      throw Error("guide menu");
    if(get("variant").textContent!==(repeat?"Round":"Guide")) throw Error("active variant");
    for(let g=0;g<guide.length;g++){
      const original=get("pair").value;
      change(guide,g);
      if(get("pair").value!==original) throw Error("pair reset");
      for(let t=0;t<get("track").length;t++){
        change(get("track"),t);
        const group = {track:get("track").value,totals:[],fast:[]};
        for(let i=0;i<4;i++) {
          const bar=get("bar"+i);
          bar.click();
          if(bar.getAttribute("aria-pressed")!=="true") throw Error("rule");
          group.totals.push(bar.querySelector(".number").textContent);
          if(i===1||i===2) group.fast.push(get("compare").textContent);
        }
        get("before").click();
        group.policies=[];
        for(let i=0;i<4;i++){
          const bar=get("bar"+i);
          bar.click();
          group.policies.push(bar.querySelector(".number").textContent);
        }
        get("upper").click();
        groups.push(group);
        if(t!==0) continue;
        for(let p=0;p<get("pair").length;p++){
          change(get("pair"),p);
          const results=[], delays=[];
          const cells=[...get("times").querySelectorAll("td")].map(cell=>cell.textContent);
          for(let i=0;i<4;i++) {
            get("bar"+i).click();
            if(get("timing").hidden !== (i===0||i===3))throw Error("wrong time panel");
            if(i===1||i===2){
              const delay=get("timingVerdict").dataset.delay;
              const [x,y]=[...get("timingRows").rows].map(row=>[...row.querySelectorAll("td")].map(cell=>{
                const key=cell.querySelector("small").textContent;
                const raw=cell.lastChild.textContent;
                return {key,t:raw==="—"?Infinity:Math.round(1000*Number(raw))};
              }));
              if(x[0].key[i-1]!==x[1].key[i-1]||y[0].key[2-i]!==y[1].key[2-i])throw Error("time witness");
              const slows=x.map((v,k)=>v.t<y[k].t?y[k].t-v.t:0);
              if(String(Math.max(...slows))!==delay)throw Error("witness delay");
              delays.push(delay);
            }
            const n=Number(get("pairResult").textContent.charAt(0));
            let ties=0;
            const seen = new Set();
            do{
              const pick=[...get("times").rows].map(row=>
                [...row.querySelectorAll("td")].findIndex(x=>x.classList.contains("chosen")));
              if(pick.includes(-1)) throw Error("missing selection");
              if((i&1) && (pick[0]>>1)!==(pick[1]>>1)) throw Error("different first");
              if((i&2) && (pick[0]%2)!==(pick[1]%2)) throw Error("different last");
              if(get("times").querySelectorAll("td.chosen.win").length!==n) throw Error("invalid recommendation");
              if(seen.has(pick.toString()))break;
              seen.add(pick.toString());
              if(++ties>16) throw Error("choice cycle");
              if(get("alternate").disabled)break;
              get("alternate").click();
            }while(true);
            results.push([n,ties]);
          }
          const chosen=[], ends=()=>[...get("times").rows].map(row=>
            [...row.querySelectorAll("td")].findIndex(x=>x.classList.contains("chosen")));
          get("before").click();
          for(let i=0;i<4;i++){
            get("bar"+i).click();
            if(!get("timing").hidden) throw Error("timing before search");
            chosen.push(ends());
            if(get("alternate").disabled !== (i!==1)) throw Error("coin option");
            if(i===1){get("alternate").click(); chosen.push(ends());}
          }
          get("upper").click();
          if(get("repeat").hidden===repeat) throw Error("incorrect repetition panel");
          if(get("joint").hidden) throw Error("missing choice counts");
          const counts=[...get("joint").textContent.matchAll(/(\d+) of 8/g)].map(m=>Number(m[1]));
          let margins=[];
          if(repeat){
            margins=[...get("margins").rows].map(row=>{
              const values=[...row.cells].map(td=>td.textContent);
              if(!row.cells[g+2].classList.contains("current")||row.querySelectorAll(".current").length!==1)
                throw Error("wrong active round");
              return [values[0],values[1],...values.slice(2).map(Number)];
            });
          }
          all.push({cells,results,chosen,delays,counts,margins});
        }
      }
    }
  }
  return {groups,all};
}"""


def expected_margins(records, donor):
    rounds = [
        {
            name: dict(zip(analysis.BLOCKS, (int(t.finish is not None) for t in row), strict=True))
            for name, row in zip("AB", pair.matrix, strict=True)
        }
        for pair in records
    ]
    s = independent.audit_rounds(rounds, donor["fast"], donor["probe"])
    table = []
    for rule in ("last", "first", "fast", "probe"):
        own, rival = ("first", "last") if rule == "first" else ("last", "first")
        info = s["full"][rule]
        key = info["assignment"]
        values = [record["n_" + own][key] - record[rival] for record in s["rounds"]]
        table.append([rule.title(), "/".join(key), *values, info["margin"]])
    return table


def expected_pair(pair, metrics, donor, margins=None):
    cells = ["—" if tr.finish is None else f"{tr.finish / 1000:.3f}" for row in pair.matrix for tr in row]
    results = []
    for k, positions in analysis.POSITIONS.items():
        ceiling = metrics[k]
        ties = 0
        for i, a in enumerate(analysis.BLOCKS):
            for j, b in enumerate(analysis.BLOCKS):
                if all(a[f] == b[f] for f in positions):
                    wins = int(pair.matrix[0][i].finish is not None) + int(pair.matrix[1][j].finish is not None)
                    require(wins <= ceiling, "wrong bound")
                    ties += int(wins == ceiling)
        results.append([ceiling, ties])
    fast = [0, 2] if pair.saved[0] <= pair.saved[1] else [1, 3]
    probe = [0, 2] if donor == "A" else [1, 3]
    target = times.compare(tuple(tuple(t.finish for t in row) for row in pair.matrix))
    delays = ["Infinity" if target[k] is None else str(target[k]) for k in ("to_last", "to_first")]
    counts = [n if c == 2 else 0 for c, n in results[1:3]]
    return dict(
        cells=cells,
        results=results,
        chosen=[[0, 3], [0, 2], [1, 3], fast, probe],
        delays=delays,
        counts=counts,
        margins=margins or [],
    )


def check(path, panels, donors, *, four_fixture=None):
    from playwright.sync_api import sync_playwright

    issues = []
    with sync_playwright() as api:
        browser = api.chromium.launch(
            headless=True, executable_path=str(CHROME), args=["--disable-background-networking"]
        )
        try:
            page = browser.new_page(offline=True)
            page.on("pageerror", lambda e: issues.append(str(e)))
            page.on("request", lambda r: None if r.url == path.as_uri() else issues.append(r.url))
            page.goto(path.as_uri())
            page.locator("#timingQuestion").click(timeout=7000)
            page.locator("#delayExample").click(timeout=7000)
            require(
                page.locator("#timingVerdict").get_attribute("data-delay") == "130"
                and "Summer 7" in page.locator("#pair option:checked").inner_text(),
                "the largest delay on the original panel",
            )
            page.locator("#bar2").click(timeout=7000)
            page.locator("#lossExample").click(timeout=7000)
            require(page.locator("#timingVerdict").get_attribute("data-delay") == "Infinity", "lost finish example")
            for width in (320, 390, 510, 511, 640, 740, 741, 768, 1024, 1320):
                page.set_viewport_size(dict(width=width, height=840))
                for mode in ("before", "upper"):
                    page.locator("#" + mode).click(timeout=7000)
                    for n in range(4):
                        page.locator("#bar" + str(n)).click(timeout=7000)
                        require(page.evaluate("document.body.scrollWidth <= window.innerWidth"), "horizontal overflow")
            if len(panels) > 1:
                page.select_option("#panel", "1")
                page.select_option("#pair", "15")
                page.select_option("#guide", "2")
                require(page.input_value("#pair") == "15", "guide switch changed pair")
                for width in (320, 390, 510, 511, 640, 740, 741, 768, 1024, 1320):
                    page.set_viewport_size(dict(width=width, height=840))
                    require(page.evaluate("document.body.scrollWidth <= window.innerWidth"), "guide menu overflow")
            if len(panels) > 4:
                page.select_option("#panel", "2")
                if len(panels) == 8:
                    page.select_option("#pair", "9")
                    page.select_option("#guide", "2")
                    require(page.input_value("#pair") == "9", "round switch changed pair")
                    page.locator("#repeat summary").click()
                page.locator("#before").click()
                page.locator("#bar2").click()
                for width in (320, 375, 510, 511, 768, 1320):
                    page.set_viewport_size(dict(width=width, height=840))
                    require(page.evaluate("document.body.scrollWidth <= window.innerWidth"), "fresh panel overflow")
                page.locator("#upper").click()
            actual = page.evaluate(CHECK)
            if page.locator("#viewQuarters").count():
                import acg_segments_window_check as fine

                if four_fixture is None:
                    four_fixture = {
                        "Nine": explorer.block_tables(explorer.OUT / "layouts"),
                        "Fresh": explorer.block_tables(explorer.OUT / "fast"),
                    }
                fine.run(page, four_fixture)
            require(not issues, "unexpected Chromium activity or output")
        finally:
            browser.close()

    expected = []
    groups = iter(actual["groups"])
    margins = {}
    if len(panels) == 8:
        margins = {key: expected_margins([p[0][key] for p in panels[-4:]], donors[-1][key]) for key in panels[-1][0]}
    for idx, ((inputs, data), dec) in enumerate(zip(panels, donors, strict=True)):
        expected.extend(
            expected_pair(inputs[k], r, dec[k]["probe"], margins.get(k) if idx >= 4 else None)
            for k, r in data["pairs"].items()
        )
        for track, out in [("", data["totals"]), *data["tracks"].items()]:
            total = 2 * sum((not track or k[0] == track) for k in inputs)
            row = next(groups)
            require(
                row["track"] == track and row["totals"] == [f"{out[k]} / {total}" for k in analysis.POSITIONS],
                "bar mismatch",
            )
            n = 0
            for k, pair in inputs.items():
                if not track or k[0] == track:
                    x = dec[k]["probe"]
                    n += analysis.policy(pair, ("A" + x, "B" + x))["finishes"]
            coin = (out["own_first_min"] + out["own_first_max"]) / 2
            policies = [out["own"], coin, out["fast_last"]["finishes"], n]
            require(row["policies"] == [f"{v:g} / {total}" for v in policies], "wrong pre-search policies")
            for i, key in enumerate(("fast_first", "fast_last")):
                require(
                    row["fast"][i].endswith(" " + str(out[key]["finishes"]) + " of " + str(total) + "."), "faster rule"
                )
    require(next(groups, None) is None and expected == actual["all"], "pair, outcome or tie mismatch")
    print(
        len(expected),
        "cases in Chromium. Cells, ceilings, choices, delays, ties, margins and totals matched.",
    )


def validate(preview=False, earlier=False):
    secure_network()
    old = analysis.evaluate("old")
    dec = endings.decisions()
    if preview:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "preview.html"
            target.write_text(explorer.render([explorer.series("Five", report.cases("Five", *old))]))
            check(target, [old], [dec["old"]])
    else:
        panels = [old, analysis.evaluate("new"), *explorer.alternatives()]
        choices = [dec["old"], dec["new"], dec["new"], dec["new"]]
        if earlier:
            with tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp) / "preview.html"
                target.write_text(explorer.generate(earlier=True))
                check(target, panels, choices)
            return
        require(explorer.OUTPUT.read_text() == explorer.generate(), "stale copy")
        fresh, decisions = explorer.prospective()
        panels.append(fresh)
        choices.append(decisions)
        panels.extend(explorer.rounds())
        choices.extend([decisions] * 3)
        check(explorer.OUTPUT, panels, choices)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--earlier", action="store_true")
    validate(earlier=args.parse_args().earlier)
