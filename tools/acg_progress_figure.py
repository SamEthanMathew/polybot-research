"""Draw the intermediate outcomes from the completed checkpoint replay study."""
import argparse

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

if __package__:
    from . import acg_penalty_figures as plots
else:
    import acg_penalty_figures as plots


def render(summary):
    methods = ["own", "matched", "aligned"]
    data = [summary["all"][k] for k in methods]
    assert all(d["n"] == 161 for d in data)
    with mpl.rc_context(plots.original.MPL):
        fig = plt.figure(figsize=(plots.WIDTH, 1.42))
        for j, (key, title) in enumerate([("next_checkpoint", "(a) Next checkpoint"), ("finish", "(b) Finish")]):
            ax = fig.add_axes([.20 + .423*j, .207, .36, .522])
            base = np.zeros(3)
            for names, label, shade in [
                (["ahead"], "Ahead", ".08"),
                (["tied", "behind"], "Tied or behind", ".51"),
                (["missing"], "Unreached", ".89"),
            ]:
                ns = [sum(d[key][name] for name in names) for d in data]
                ax.barh([2, 1, 0], ns, left=base, height=.73, label=label, color=shade, edgecolor="none")
                for i, n in enumerate(ns):
                    if n >= 20:
                        ax.text(base[i]+n/2, 2-i, str(n), ha="center", va="center",
                                color="black" if shade==".89" else "white", size=7.5)
                base += ns
            assert (base == 161).all()
            ax.set(xlim=(0, 161), ylim=(-.48, 2.48), xticks=[0, 80, 161], yticks=[2, 1, 0],
                   yticklabels=[] if j else ["Own inputs", "One match", "Aligned"])
            ax.set_title(title, loc="left", pad=2)
            ax.tick_params(length=0, pad=3)
            ax.spines[["left", "bottom"]].set_visible(False)
        handles, labels = ax.get_legend_handles_labels()
        fig.legend(handles, labels, ncol=3, loc="upper center", bbox_to_anchor=(.54, 1.02),
                   handlelength=1.2, handletextpad=.45, frameon=False, borderpad=0, columnspacing=1.9)
        return plots.pdf(fig)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    data = plots.study.read(plots.study.OUT / "progress_summary.json")
    target = plots.FOLDER / "progress.pdf"
    result = render(data)
    if args.write:
        target.write_bytes(result)
    assert result == target.read_bytes()
    print("Verified intermediate crossings and finishing outcomes in progress.pdf.")
