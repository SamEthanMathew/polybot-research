"""Generate compact numerical tables and a print-width cumulative finish figure."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path

import acg_tail_validation as validation
import acg_tail_verify as verify

OUT = verify.OUT
DOC = validation.DOC
PLAN = DOC / "figure-plan.md"
POINTS = (300,500,1000,2000)
WIDTH = 122/25.4


def encode(rows):
    data = io.StringIO()
    writer = csv.DictWriter(data,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return data.getvalue().encode()


def table(summary):
    rows = []
    def add(group,level,h,m,row):
        part = dict(group=group,level=level,playback_ms=h,assignment=m,
                    cases=row["attempts"],previous_finishes=row["previous"],
                    previous_timeouts=row["limits"],**row["paired"])
        assert row["limits"] == sum(row["paired"].values())
        for p in verify.ARMS:
            for point in POINTS[1:]:
                part[f"{p}_added_by_{point}"] = row[p]["added_by"][str(point)]
            part[f"{p}_cumulative"] = row[p]["total"]
            part[f"{p}_ticks"] = row[p]["ticks"]
            part[f"{p}_successful_strict_violations"] = row[p]["successful_strict_violations"]
        rows.append(part)
    for group,strata in (
        ("overall",{"all":summary["overall"]}),
        ("track",summary["by_track"]),
        ("receiver",summary["by_receiver"]),
    ):
        for name,counts in sorted(strata.items()):
            for h,m in verify.CELLS:
                add(group,name,h,m,counts["cells"][f"{h}_{m}"])
    for key in verify.STAGES:
        add("prior_stage",key,8000,"exchange",summary["prior_stage_8s_exchanged"][key])
    assert len(rows) == 37
    return rows


def events(summary, hist, tails):
    result = []
    for h,m in verify.CELLS:
        cell = summary["overall"]["cells"][f"{h}_{m}"]
        jobs = [j for j in tails if j[4:] == (h,m)]
        assert len(jobs) == cell["limits"]
        for p in verify.ARMS:
            finishes = Counter(tails[j][p]["endpoint"]["frame"] - hist[j]["base_ms"]
                               for j in jobs if tails[j][p]["endpoint"]["finished"])
            assert all(300 < t <= 2000 for t in finishes)
            added = 0
            for offset in sorted(set(finishes).union(POINTS)):
                added += finishes[offset]
                if offset in POINTS[1:]:
                    assert added == cell[p]["added_by"][str(offset)]
                result.append(dict(playback_ms=h,assignment=m,policy=p,offset_ms=offset,
                                   new_at_offset=finishes[offset],additional=added,
                                   cumulative=added+cell["previous"]))
            assert added == cell[p]["added"]
    return result


def paired(summary, hist, tails):
    receivers = sorted({j[:4] for j in hist})
    assert len(receivers) == 244
    cells = summary["overall"]["cells"]
    rows = []
    for h in (3000,8000):
        for p in verify.ARMS:
            for threshold in POINTS:
                def finished(job):
                    if hist[job]["finish_ms"] is not None:
                        return True
                    end = tails[job][p]["endpoint"]
                    return end["finished"] and end["frame"] <= hist[job]["base_ms"] + threshold

                observed = Counter((finished((*j,h,"own")),finished((*j,h,"exchange"))) for j in receivers)
                both = observed[True,True]
                own = observed[True,False]
                borrowed = observed[False,True]
                neither = observed[False,False]
                assert both+own+borrowed+neither == len(receivers)
                for assignment,n in (("own",both+own),("exchange",both+borrowed)):
                    cell = cells[f"{h}_{assignment}"]
                    assert n == cell["previous"] + cell[p]["added_by"].get(str(threshold),0)
                rows.append(dict(playback_ms=h,policy=p,allowance_ms=threshold,receivers=len(receivers),
                                 both=both,own_only=own,borrowed_only=borrowed,neither=neither,
                                 gap_numerator=own-borrowed))
    return rows


def checkpoint_rows(hist, strata, a, b):
    """Post-hoc partition of the original timeouts using only actual replayed crossings."""
    prior = {verify.label(r):r for r in verify.read(verify.RELEASE)["rows"] if verify.label(r) in hist}
    groups = [("overall","all",list(b))]
    groups += [("cell",f"{h}_{m}",[j for j in b if j[4:]==(h,m)]) for h,m in verify.CELLS]
    groups += [("track",name,[j for j in b if j[0]==name]) for name in verify.TRACKS]
    groups += [("receiver",r,[j for j in b if j[3]==r]) for r in ("standard","once")]
    groups += [("prior_stage",s,[j for j in b if strata.get(j)==s]) for s in verify.STAGES]
    groups += [("all_prior_stage",s,[j for j in b if verify.stage(prior[j])==s]) for s in verify.STAGES]
    rows = []
    def winners(r):
        return [(x["a"],x["index"],x["draws"]) for x in r["path"]]
    for group,level,jobs in groups:
        for flag in (1,0):
            keys = [j for j in jobs if (len(a[j]["check"]["crossings"]) ==
                                       len(a[j]["check"]["reference_crossings"])) == flag]
            cell = verify.cell(keys,hist,b)
            same = {j for j in keys if winners(hist[j])==winners(prior[j])}
            timely = {j for j in keys if flag and not a[j]["check"]["strict_violations"]}
            result = dict(group=group,level=level,all_checkpoints_at_cutoff=flag,timeouts=len(keys),
                          same_winners_under_prior_cutoffs=len(same),all_timely=len(timely),
                          all_timely_and_same_winners=len(timely & same),
                          with_late_crossing_at_cutoff=sum(bool(a[j]["check"]["strict_violations"]) for j in keys),
                          **cell["paired"])
            for p in verify.ARMS:
                counts = [(len(a[j]["check"]["crossings"]),len(b[j][p]["check"]["crossings"]),
                           len(a[j]["check"]["reference_crossings"])) for j in keys]
                assert all(start <= end <= required for start,end,required in counts)
                result[p+"_finishes"] = cell[p]["added"]
                result[p+"_all_timely_finishes"] = sum(b[j][p]["endpoint"]["finished"] for j in timely)
                result[p+"_gained_checkpoint"] = sum(start<end for start,end,_ in counts)
                result[p+"_all_by_end"] = sum(end==required for _,end,required in counts)
            rows.append(result)
    assert len(rows)==44
    for group in ("overall","cell","track","receiver","prior_stage","all_prior_stage"):
        assert sum(r["timeouts"] for r in rows if r["group"]==group) == (221 if group=="prior_stage" else 385)
    return rows


def checkpoint_bounds(summary, rows):
    """Necessary counts conditional on retaining prior finishes. Chosen after the study."""
    table = {r["level"]:r for r in rows if r["group"]=="cell" and r["all_checkpoints_at_cutoff"]}
    n = summary["overall"]["gap_numerators"]["previous"]["d8_minus_d3"]
    all3 = summary["overall"]["cells"]["3000_own"]["limits"]
    complete3 = table["3000_own"]["timeouts"]
    complete8 = table["8000_exchange"]["timeouts"]
    return dict(minimum_numerator_without_new_crossings=n-complete3-complete8,
                necessary_missing_checkpoint_8s_borrowed=max(0,n-all3-complete8))


def checkpoint_audit(hist, a, b):
    """Post-hoc audit from actual crossing frames, independently of the planner's guard."""
    prior = {verify.label(r):r for r in verify.read(verify.RELEASE)["rows"] if verify.label(r) in b}
    assert set(prior) == set(b)
    missing,late,same,late_counts = set(),set(),set(),Counter()
    gained = {p:0 for p in verify.ARMS}
    decisions = {}
    for j in b:
        observed = a[j]["check"]["crossings"]
        source = a[j]["check"]["reference_crossings"]
        assert len(observed) == a[j]["endpoint"]["checkpoint"] <= len(source)
        if len(observed) < len(source):
            missing.add(j)
        late_counts[j] = sum(t-source[k]>2000 for k,t in enumerate(observed))
        assert late_counts[j] == len(a[j]["check"]["strict_violations"])
        if late_counts[j]:
            late.add(j)
        for p in verify.ARMS:
            full = b[j][p]["check"]["crossings"]
            assert full[:len(observed)] == observed
            gained[p] += len(full)-len(observed)
        before,after = ([tuple(d[k] for k in ("a","index","draws")) for d in row["path"]]
                        for row in (prior[j],hist[j]))
        decisions[j] = before,after
        if before == after:
            same.add(j)
    timely = set(b)-missing-late
    limits = {j for j,r in prior.items() if r["terminal"]=="limit"}
    exceptions = []
    for j in sorted(limits-timely):
        before,after = decisions[j]
        diff = next(([list(x),list(y)] for x,y in zip(before,after) if x!=y),None)
        exceptions.append(dict(job=list(j),prior_ending=verify.stage(prior[j]),
                               reference_crossings=a[j]["check"]["reference_crossings"],
                               crossings=a[j]["check"]["crossings"],
                               strict_violations=a[j]["check"]["strict_violations"],
                               first_different_decision=diff,
                               finishes={p:b[j][p]["endpoint"]["finished"] for p in verify.ARMS}))
    def group(keys):
        prior_stage = Counter(verify.stage(prior[j]) for j in keys)
        return dict(n=len(keys),with_late_crossing=len(keys & late),missing=len(keys & missing),
                    late_crossings=sum(late_counts[j] for j in keys),same_winners=len(keys & same),
                    prior_endings={s:prior_stage[s] for s in verify.STAGES},
                    finishes={p:sum(b[j][p]["endpoint"]["finished"] for j in keys) for p in verify.ARMS})
    return dict(timeouts=group(set(b)),all_timely=group(timely),others=group(missing|late),
                all_reached_but_late=group(late-missing),missing_with_late_observed=group(late & missing),
                missing_no_late_observed=group(missing-late),prior_limit=group(limits),
                additional_crossings=gained,prior_limits_outside_all_timely=exceptions)


def render(summary,points,ext):
    import matplotlib as mpl
    mpl.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.ticker import MaxNLocator

    style = {"font.family":"DejaVu Sans","font.size":7.5,"axes.titleweight":"bold",
             "axes.titlesize":7.7,"axes.titlepad":4,"axes.spines.top":False,
             "axes.spines.right":False,"axes.linewidth":0.5,"axes.axisbelow":True,
             "xtick.labelsize":6.8,"ytick.labelsize":7,"xtick.major.size":2,
             "ytick.major.size":2,"xtick.major.pad":2,"ytick.major.pad":2,
             "xtick.major.width":0.5,"ytick.major.width":0.5,
             "grid.color":".86","grid.linewidth":0.45,"pdf.fonttype":42,"pdf.compression":9}
    with mpl.rc_context(style):
        fig, axes = plt.subplots(2,2,figsize=(WIDTH,3.30),sharex=True,sharey=True)
        fig.subplots_adjust(left=.116,right=.962,bottom=.147,top=.826,hspace=.43,wspace=.17)
        top = max(4,max(x["additional"] for x in points))
        yticks = MaxNLocator(nbins=4,integer=True,min_n_ticks=3).tick_values(0,top)
        look = {
            "aligned":dict(color=".47",lw=2.0,solid_capstyle="butt"),
            "standard":dict(color=".04",lw=1.02,ls=(0,(3,1.9))),
        }
        def marker(policy):
            return (dict(marker="o",ms=4.1,mfc="white",mec=".35",mew=.8) if policy == "aligned"
                    else dict(marker="s",ms=2.1,mfc=".03",mec=".03",mew=.4))

        for ax,(h,m) in zip(axes.flat,verify.CELLS,strict=True):
            cell = summary["overall"]["cells"][f"{h}_{m}"]
            name = "own" if m == "own" else "borrowed"
            ax.set_title(f"{h//1000} s {name} ({cell['limits']} timeouts)",loc="left")
            ax.set(xlim=(275,2030),ylim=(-.035*yticks[-1],1.053*yticks[-1]),
                   xticks=[300,500,1000,1500,2000],yticks=yticks)
            ax.grid(axis="y")
            for k,p in enumerate(verify.ARMS):
                data = [x for x in points if (x["playback_ms"],x["assignment"],x["policy"]) == (h,m,p)]
                assert data[0]["additional"] == 0 and data[-1]["additional"] == cell[p]["added"]
                x = [r["offset_ms"] for r in data]
                y = [r["additional"] for r in data]
                ax.step(x,y,where="post",**look[p],zorder=3+k)
                mark = [x.index(v) for v in POINTS[1:]]
                ax.plot([x[i] for i in mark],[y[i] for i in mark],ls="none",clip_on=False,
                        zorder=6+k,**marker(p))
        handles = [Line2D([],[],label=title,**look[p],**marker(p))
                   for p,title in zip(verify.ARMS,("Aligned replay","Standard search"),strict=True)]
        fig.legend(handles=handles,loc="upper center",ncol=2,frameon=False,
                   bbox_to_anchor=(.534,1.0),columnspacing=2.2,handlelength=2.8)
        fig.text(.013,.49,"Additional finishes",va="center",rotation=90)
        fig.text(.535,.022,"Time beyond the starting lap T (ms)",ha="center")
        buf = io.BytesIO()
        metadata = ({"Title":"Late finishes after fixed PolyTrack controls",
                     "CreationDate":None,"ModDate":None,"Creator":"Matplotlib"}
                    if ext=="pdf" else {"Software":"Matplotlib"})
        fig.savefig(buf,format=ext,metadata=metadata,dpi=240)
        plt.close(fig)
        return buf.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    args = parser.parse_args()
    hist,strata,a,b = verify.read_verified()
    summary = verify.summarize(hist,strata,a,b)
    assert verify.read(OUT / "summary.json") == summary
    extra = validation.verify()
    assert extra["accepted"] == summary["work"]["extension"]["distinct_late_successes"]
    points = events(summary,hist,b)
    progress = checkpoint_rows(hist,strata,a,b)
    outputs = {"cells.csv":encode(table(summary)),"finish-events.csv":encode(points),
               "paired-recovery.csv":encode(paired(summary,hist,b)),
               "acg_tail_checkpoints.csv":encode(progress),
               **{f"late-finishes.{ext}":render(summary,points,ext) for ext in ("pdf","png")}}
    import matplotlib
    inputs = [verify.PHASE_A,verify.PHASE_B,OUT / "summary.json",validation.OUTPUT,PLAN,
              Path(verify.__file__),Path(validation.__file__),Path(__file__)]
    meta = dict(matplotlib=matplotlib.__version__,checks=extra,
                post_hoc_checkpoint_bounds=checkpoint_bounds(summary,progress),
                post_hoc_checkpoint_audit=checkpoint_audit(hist,a,b),
                inputs={str(p.resolve().relative_to(verify.ROOT)):verify.sha(p) for p in inputs},
                outputs={name:hashlib.sha256(content).hexdigest() for name,content in outputs.items()})
    outputs["display.json"] = (json.dumps(meta,sort_keys=True,indent=2)+"\n").encode()
    for name,content in outputs.items():
        path = OUT / name
        if args.write:
            path.write_bytes(content)
        else:
            assert path.read_bytes() == content, f"stale output {name}"
    print("Wrote" if args.write else "Verified","all late-finish tables and figures.")


if __name__ == "__main__":
    main()
