"""Exercise the four-block controls and compare all results with the Python checker."""

from __future__ import annotations

from itertools import product

import acg_keep_audit as audit
import acg_segments_results as q
from acg_report_io import require

# Exercise native buttons and read their visible labels, times and counts. Do
# not depend on the page's internal rules or assignment generation.
CHECK = r"""() => {
  const el=id=>document.getElementById(id);
  const change=(id,i)=>{el(id).selectedIndex=i;el(id).dispatchEvent(new Event("change"));};
  const numbers=id=>el(id).textContent.match(/\d+/g).map(Number);
  const pick=()=>[...el("chosenFour").rows].map(tr=>tr.cells[1].textContent);
  const ticks=()=>[...el("chosenFour").rows].map(tr=>{
    const x=tr.cells[2].textContent;
    return x==="—"?null:Math.round(Number(x)*1000);
  });
  const cost=()=>Number(el("fourBill").textContent.split(" ")[0].replaceAll(",",""));
  const set=mask=>{
    [...el("fourToggles").children].forEach((b,i)=>{
      if((b.getAttribute("aria-pressed")==="true")!==mask.includes(String(i+1)))b.click();
    });
  };
  const selected=()=>[...el("fourToggles").children].map(
    (x,i)=>x.getAttribute("aria-pressed")==="true"?i+1:""
  ).join("");
  const charts=[], cases=[];
  const allMasks=["","1","2","3","4","12","13","14","23","24","34","123","124","134","234","1234"];
  for(let k=0;k<el("fourTrack").length;k++){
    change("fourTrack",k);
    const track=el("fourTrack").value;
    const entries=[];
    for(const b of el("fourChart").children){
      b.click();
      if(selected()!==b.dataset.positions)throw Error("row did not select blocks");
      const visual=[...b.children].slice(2).map(x=>Number(x.textContent));
      const lengths=[...b.querySelectorAll(".fill,.fastbar")]
        .map(x=>Math.round(parseFloat(x.style.width)*el("fourPair").length/100));
      if(String(visual)!==String(lengths))throw Error("lengths disagree");
      entries.push([selected(),...visual]);
    }
    const totals={};
    for(const mask of allMasks){
      set(mask);
      if(mask!==selected())throw Error("position controls failed");
      totals[mask]=[...numbers("fourTotal"),...numbers("fourScore")];
      const active=[...el("fourChart").children].filter(x=>x.getAttribute("aria-pressed")==="true");
      if(active.length!==Number(mask.length===2))throw Error("chart selection");
    }
    charts.push({track,entries,totals});
  }
  change("fourTrack",0);
  for(let p=0;p<el("fourPair").length;p++){
    change("fourPair",p);
    const label=el("fourPair").selectedOptions[0].textContent;
    const masks={};
    for(const mask of allMasks){
      el("fourBest").click();
      set(mask);
      if(el("fourPair").selectedIndex!==p)throw Error("pair changed");
      const [best,turn,number]=numbers("fourCount");
      const info={best,number,pick:pick(),ticks:ticks(),cost:cost(),counts:numbers("fourNumbers")};
      if(turn!==1)throw Error("tie did not reset");
      const each=[...el("fourAll").rows];
      if(each.length!==16 || new Set(each.map(a=>a.cells[0].textContent)).size!==16)throw Error("missing window");
      for(const row of each){
        const w=row.cells[0].textContent;
        const group=[...w].filter((x,i)=>mask.includes(String(i+1))).join("")||"All";
        if(group!==row.cells[1].textContent)throw Error("wrong grouping");
      }
      const checkPick=()=>{
        for(let d=0;d<2;d++){
          const chosen=[...el("fourAll").rows].filter(x=>x.cells[d+2].classList.contains("pick"));
          if(chosen.length!==1||chosen[0].cells[0].textContent!==pick()[d]||
             chosen[0].cells[d+2].textContent!==el("chosenFour").rows[d].cells[2].textContent)
             throw Error("outline discrepancy");
          const flags=[...el("chosenFour").rows[d].querySelectorAll(".slotMark span")]
            .map((x,i)=>x.classList.contains("required")?i+1:"").join("");
          if(flags!==mask)throw Error("shared highlighting");
        }
      };
      checkPick();
      if(el("fourAlternatives").disabled!==(number===1))throw Error("tie control");
      if(number>1){
        el("fourAlternatives").click();
        checkPick();
        if(String(pick())===String(info.pick)||numbers("fourCount")[0]!==best)throw Error("bad alternative choice");
      }
      el("fourFast").click();
      checkPick();
      info.fast=pick();
      info.fastHits=numbers("fourCount")[0];
      info.fastCost=cost();
      if(!el("fourAlternatives").hidden)throw Error("fast alternatives");
      masks[mask]=info;
    }
    const minimal=[];
    for(let j=0;j<el("fourOptions").children.length;j++){
      el("fourOptions").children[j].click();
      if(numbers("fourCount")[0]!==2)throw Error("lost minimal witness");
      minimal.push([..."1234"].filter(s=>!selected().includes(s)).join(""));
    }
    const values=[...el("fourAll").rows].map(tr=>[tr.cells[0].textContent,...[2,3].map(c=>{
      const x=tr.cells[c].textContent;
      return x==="—"?null:Math.round(Number(x)*1000);
    })]);
    cases.push({label,masks,minimal,values});
  }
  el("fourNext").click();
  if(el("fourPair").selectedIndex!==0)throw Error("next pair");
  el("fourPrev").click();
  if(el("fourPair").selectedIndex!==cases.length-1)throw Error("previous pair");
  return {charts,cases};
}"""

# Read the menu, actual retained cells (including failed retries), and selected
# assignment through the interface. A stale shared-block selection must not
# change the common ending in either matched comparison.
MATCHED = r"""keep => {
  const el=id=>document.getElementById(id);
  const numbers=id=>el(id).textContent.replace(/Keep [12]/g,"Keep").match(/\d+/g).map(Number);
  const change=(id,i)=>{el(id).selectedIndex=i;el(id).dispatchEvent(new Event("change"));};
  const number=x=>Number(x.replaceAll(",",""));
  const pick=()=>[...el("chosenFour").rows].map(tr=>tr.cells[1].textContent);
  const charts=[], cases=[];
  el(keep?"fourKeep":"fourSwap").click();
  const rows=()=>[...el("testRows").rows];
  for(let t=0;t<el("fourTrack").length;t++){
    change("fourTrack",t);
    const track=el("fourTrack").value;
    const values=Object.fromEntries(rows().map(row=>
      [row.dataset.choice,[...row.cells].slice(1).map(x=>number(x.textContent))]));
    const work=el("testWork").textContent;
    const reason=keep?[...work.matchAll(/([\d.]+)%/g)].map(m=>Number(m[1])):
      work.replace(/Keep [12]/g,"Keep").match(/\d[\d,]*/g).map(number);
    charts.push({track,values,lead:numbers("testLead"),split:numbers("testSplit"),reason});
  }
  change("fourTrack",0);
  for(let p=0;p<el("fourPair").length;p++){
    change("fourPair",p);
    const trials={};
    for(const row of rows()){
      const key=row.dataset.choice;
      row.querySelector("button").click();
      if(el("fourPair").selectedIndex!==p ||
         el("testRows").querySelector('button[aria-pressed=true]')!==row.querySelector("button") ||
         el("testRows").querySelectorAll('button[aria-pressed=true]').length!==1)throw Error("selection");
      const retained=[[],[]], chosen=pick(), tagged=[[],[]];
      for(const line of el("fourAll").rows){
        const w=line.cells[0].textContent;
        if(line.cells[1].textContent!==w.slice(2))throw Error("wrong ending");
        for(const d of [0,1]){
          const c=line.cells[d+2];
          if(c.classList.contains("omitted")!==c.textContent.startsWith("("))throw Error("exclusions");
          if(!c.classList.contains("omitted"))retained[d].push(w);
          if(c.classList.contains("pick")){
            if(c.textContent!==el("chosenFour").rows[d].cells[2].textContent)throw Error("wrong time");
            tagged[d].push(w);
          }
        }
      }
      if(tagged.some((v,d)=>v.length!==1||v[0]!==chosen[d]))throw Error("wrong outline");
      const [steps,,,count]=el("fourBill").textContent.split(" ");
      const hits=numbers("fourCount");
      const item={retained:retained.map(a=>a.sort()),chosen,steps:number(steps),cells:Number(count),hits:hits[0]};
      const next=el("fourAlternatives");
      if(keep){
        item.counts=numbers("fourNumbers");
        item.ties=hits[2];
        if(hits[1]!==1||next.hidden||next.disabled!==(item.ties===1))throw Error("tie selection");
        if(item.ties>1){
          next.click();
          item.second=pick();
        }
      }else if(!next.hidden)throw Error("retry alternatives");
      trials[key]=item;
    }
    const button=el("fourConflict");
    const jump=button.disabled?null:(button.click(),el("fourPair").selectedIndex);
    cases.push({trials,jump});
  }
  return {charts,cases};
}"""


def expected(cases, rows, subject):
    comparison = q.compare(cases)
    track_data = {"": comparison["masks"], **comparison["tracks"]}
    for group, (track, selection) in zip(subject["charts"], track_data.items(), strict=True):
        require(group["track"] == track, "wrong track")
        require(
            group["entries"] == [[s, selection[s]["joint"], selection[s]["fast_both"]] for s in q.SIX], "wrong chart"
        )
        require(group["totals"].keys() == set(q.SHARED), "missing restrictions")
        for s, r in selection.items():
            want = [r["joint"], r["n"], r["fast_both"], r["finishes"], r["fast"], 2 * r["n"]]
            require(group["totals"][s] == want, "summary mismatch")
    for observed, p in zip(subject["cases"], cases, strict=True):
        record = cases[p]
        name = p[0].replace("-", " ").title()
        require(
            observed["label"] == f"{name} · Replicate {p[1]}" and sorted(observed["minimal"]) == record["minimal"],
            "wrong pair order or exclusion sets",
        )
        require(observed["masks"].keys() == set(q.SHARED), "missing four-block choices")
        values = [[w, *(rows[p][o][w]["finish_ms"] for o in "AB")] for w in q.WINDOWS]
        require(sorted(observed["values"]) == values, "wrong reported times")
        for s, mask in record["masks"].items():
            jobs = [rows[p][o][w] for o, w in zip("AB", mask["witness"], strict=True)]
            n = (
                mask["two"]
                if mask["best"] == 2
                else mask["choices"] - mask["zero"]
                if mask["best"]
                else mask["choices"]
            )
            want = dict(
                best=mask["best"],
                number=n,
                pick=list(mask["witness"]),
                ticks=[r["finish_ms"] for r in jobs],
                cost=sum(sum(q.cost(row["base_ms"], row).values()) for row in jobs),
                counts=[mask["two"], mask["choices"], mask["zero"]],
                fast=list(q.rule(record["faster"], s)),
                fastHits=mask["fast"],
                fastCost=mask["charged"],
            )
            require(observed["masks"][s] == want, f"four-block display mismatch {p} {s}")


def from_tables(pairs, cells):
    """Independently score the published grids, including all per-track comparisons."""

    def key(r):
        return r["track"], int(r["replicate"])

    summaries = {"": audit.verify(pairs, cells)}
    for track in sorted({p["track"] for p in pairs}):
        summaries[track] = audit.verify(
            [r for r in pairs if r["track"] == track], [r for r in cells if r["track"] == track]
        )
    rows = {key(p): {"A": {}, "B": {}} for p in pairs}
    for trial in cells:
        row = {k: int(trial[k]) for k in ("ticks", "replay", "charged", "base_ms")}
        row["finish_ms"] = int(trial["finish_ms"]) if trial["finish_ms"] else None
        rows[key(trial)][trial["opening"]][trial["window"]] = row
    cases = {}
    for p in pairs:
        jobs = rows[key(p)]
        bits = {o: {w: int(r["finish_ms"] is not None) for w, r in jobs[o].items()} for o in "AB"}
        case = q.evaluate(bits, [int(p[f"changes_{j}"]) for j in range(1, 5)], p["faster"])
        case["prefix"] = (p["track"], p["cut"], p["standard_prefix"])
        for mask, rule in case["masks"].items():
            moves = q.rule(p["faster"], mask)
            for term in ("ticks", "replay", "charged"):
                rule[term] = sum(jobs[o][w][term] for o, w in zip("AB", moves, strict=True))
        cases[key(p)] = case
    return cases, rows, summaries


def trials_for(jobs, donor, keep, key):
    def hits(words):
        return [jobs[o][w]["finish_ms"] is not None for o, w in zip("AB", words, strict=True)]

    if keep:
        fixed = {"keep1": "1", "keep2": "2", "intersection": "12", "original": "", "all": ""}
        menu = q.ANCHORS if key == "original" else q.WINDOWS
        retained = [[w for w in menu if all(w[int(j) - 1] == o for j in fixed[key])] for o in "AB"]
        legal = [(a, b) for a, b in product(*retained) if a[2:] == b[2:]]
        scores = [sum(hits(move)) for move in legal]
        best = max(scores)
        ties = [list(move) for move, score in zip(legal, scores, strict=True) if score == best]
        data = dict(chosen=ties[0], hits=best, ties=len(ties), counts=[scores.count(2), len(legal), scores.count(0)])
        if len(ties) > 1:
            data["second"] = ties[1]
        outcome = best == 2
    else:
        end = donor * 2
        fast = ["AA" + end, "BB" + end]
        other = ["AB" + end, "BA" + end]
        if key.endswith("2"):
            other.reverse()
        retained = [[w] for w in (other if key.startswith("keep") else fast)]
        if key.startswith("retry"):
            for d, ok in enumerate(hits(fast)):
                if not ok:
                    retained[d].append(other[d])
        chosen = [v[-1] for v in retained]
        outcome = hits(chosen)
        data = dict(chosen=chosen, hits=sum(outcome))
    attempts = [jobs[o][w] for o, words in zip("AB", retained, strict=True) for w in words]
    steps = sum(sum(q.cost(job["base_ms"], job).values()) for job in attempts)
    return dict(**data, retained=list(map(sorted, retained)), cells=len(attempts), steps=steps), outcome


def check_matched(cases, rows, summaries, actual, keep):
    for chart, (track, stats) in zip(actual["charts"], summaries.items(), strict=True):
        n = stats["pairs"]
        methods = stats["menus" if keep else "rules"]
        table = {
            k: [v["cells"] // (2 * n) if keep else v["finishes"], v["two"], v["charged"]] for k, v in methods.items()
        }
        a, b = chart["lead"]
        require([a, b] == [table[k][int(keep)] for k in ("keep1", "keep2")], "wrong headline")
        if keep:
            m = stats["matched"]
            split = [n, m["wins"], m["losses"], m["draws"]]
            for k, share in zip(("keep1", "keep2"), chart["reason"], strict=True):
                require(abs(share - 100 * table[k][-1] / table["all"][-1]) <= 0.051, "wrong menu charge")
        else:
            m = stats["receivers"]
            split = [2 * n, m["only1"], m["only2"], m["both"], m["neither"]]
            marginal = [2 * n - table["fast"][0]]
            for key in ("retry1", "retry2"):
                marginal.extend(table[key][j] - table["fast"][j] for j in (0, 2))
            require(chart["reason"] == marginal, "wrong incremental benefits or charges")
        require(
            chart["track"] == track and chart["values"] == table and chart["split"] == split,
            f"wrong matched results {track} {keep}",
        )
    names = summaries[""]["menus" if keep else "rules"]
    differences = []
    for j, (record, p) in enumerate(zip(actual["cases"], cases, strict=True)):
        outcome = {}
        require(record["trials"].keys() == names.keys(), "missing comparisons")
        for k in names:
            expected, outcome[k] = trials_for(rows[p], cases[p]["faster"], keep, k)
            require(record["trials"][k] == expected, f"wrong retained cells or results {p} {keep} {k}")
        if outcome["keep1"] != outcome["keep2"]:
            differences.append(j)
    for j, record in enumerate(actual["cases"]):
        order = [(j + i) % len(cases) for i in range(1, len(cases))]
        require(record["jump"] == next((k for k in order if k in differences), None), "wrong next difference")


def run(page, fixture=None):
    if fixture is None:
        pairs, rows = q.inputs()
        fixture = q.calculate(pairs, rows), rows
    panels = (
        {name: from_tables(*tables) for name, tables in fixture.items()}
        if isinstance(fixture, dict)
        else {"Nine": (*fixture, None)}
    )
    page.locator("#viewQuarters").click(timeout=7000)
    require(page.is_hidden("#halves") and page.is_visible("#quarters"), "four-block pane")
    names = page.locator("#fourPanel option").evaluate_all("options => options.map(o=>o.value)")
    require(names == list(panels), "missing four-block panel")
    page.locator("#fourDetails summary").click()
    for name, (cases, rows, summaries) in panels.items():
        if len(panels) > 1:
            page.select_option("#fourPanel", name)
        for mode in ("fourShared", "fourKeep", "fourSwap"):
            page.locator("#" + mode).press("Enter")
            if mode == "fourShared":
                page.locator("#fourFast").click()
            for width in (320, 360, 390, 510, 511, 740, 810, 811, 864, 1024, 1320):
                page.set_viewport_size(dict(width=width, height=840))
                if mode == "fourShared":
                    page.locator("#fourChart button").nth(0 if width % 2 else 5).click()
                else:
                    page.locator("#testRows button").last.click()
                require(page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "four-block overflow")
        page.locator("#fourShared").click()
        page.locator("#fourBest").click()
        expected(cases, rows, page.evaluate(CHECK))
        if summaries:
            page.locator("#fourChart button").first.click()
            for keep in (True, False):
                check_matched(cases, rows, summaries, page.evaluate(MATCHED, keep), keep)
            page.locator("#fourShared").click()
            require(page.locator("#fourChart button").first.get_attribute("aria-pressed") == "true", "block reset")
        print(name, len(cases) * len(q.SHARED), "pair restrictions checked in Chromium.")
    page.locator("#viewHalves").click()
    require(page.is_visible("#halves") and page.is_hidden("#quarters"), "return from four-block pane")
