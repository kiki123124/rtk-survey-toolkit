"""Optional matplotlib illustration of the controlled experiment."""
from pathlib import Path
import csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = Path(__file__).resolve().parent
def rows(name):
    with (root/"examples"/name).open() as handle:
        return list(csv.DictReader(handle))

refs = {r["id"]:r for r in rows("control_reference.csv")}
fig, ax = plt.subplots(figsize=(8.3, 5.1), constrained_layout=True)
for scenario, color, marker in [("unbiased", "#13847c", "o"), ("shifted", "#ce6238", "s")]:
    obs = rows(f"control_{scenario}.csv")
    xs = [(float(r["easting"])-float(refs[r["id"]]["easting"]))*1000 for r in obs]
    ys = [(float(r["northing"])-float(refs[r["id"]]["northing"]))*1000 for r in obs]
    ax.scatter(xs, ys, color=color, marker=marker, s=70, alpha=.8,
               label=f"{scenario.capitalize()} (16 observations)")
    ax.scatter(sum(xs)/len(xs), sum(ys)/len(ys), marker="+", s=210, color=color, linewidth=2.5)
ax.axhline(0, lw=.8, color="#89939b")
ax.axvline(0, lw=.8, color="#89939b")
ax.annotate("Known reference", (0,0), xytext=(17,18), arrowprops={"arrowstyle":"->","color":"#60656a"})
ax.annotate("Imposed shift\n(+120, −80) mm", (120,-80), xytext=(35,-65),
            arrowprops={"arrowstyle":"->","color":"#ce6238"})
ax.set_title("Same repeatability, different reference agreement", loc="left", fontweight="bold")
ax.set_xlabel("Easting residual relative to reference (mm)")
ax.set_ylabel("Northing residual relative to reference (mm)")
ax.set_xlim(-25,150); ax.set_ylim(-110,35)
ax.set_aspect("equal", adjustable="box")
ax.grid(alpha=.18)
ax.legend(loc="lower left",frameon=False)
ax.text(.02,.98,"Synthetic observations; four identical patterns overlap.",
        transform=ax.transAxes,va="top",fontsize=9,color="#5b626a")
ax.spines["top"].set_visible(False); ax.spines["right"].set_visible(False)
fig.savefig(root/"studies"/"reference_bias.png",dpi=170,facecolor="white")
