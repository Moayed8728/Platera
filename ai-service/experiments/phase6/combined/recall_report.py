"""Plot the frozen recall policies and clearly distinguish calibration from diagnosis."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import PercentFormatter

from combined_data import digest, write
from report import ACCENT, INK, MUTED, paragraph, table


COLORS = {"ann": "#086a62", "dnn": "#395783"}


def page(number, title, subtitle):
    fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
    fig.text(.085, .944, "PLATERA / PHASE 6 SEMANTIC MATCHING", color=ACCENT, fontsize=10, weight="bold")
    fig.text(.085, .889, title, color=INK, fontsize=24, weight="bold")
    fig.text(.085, .848, subtitle, color=MUTED, fontsize=9)
    fig.text(.085, .046, "FROZEN HEADS  /  EXPOSED DEVELOPMENT DIAGNOSTIC", color=MUTED, fontsize=8)
    fig.text(.912, .046, f"{number:02d}", ha="right", color=ACCENT, fontsize=9)
    return fig


def pct(value):
    return f"{100*value:.2f}%"


def intro(policy, diagnostic):
    fig = page(1, "Recall and rejection", "Optimize acceptance while holding the encoder, shortlist and both ranking heads fixed")
    rows = []
    for name, results in diagnostic["models"].items():
        old = results["fallback"]
        selected = results["operating_points"][results["selected_budget"]]
        rows.extend([[name.upper(), "Fallback", pct(old["exact_supported_recall"]), pct(old["unsupported_far"]),
                      str(old["supported_wrong_id"]), pct(old["exact_accuracy"])],
                     [name.upper(), "Selected", pct(selected["exact_supported_recall"]), pct(selected["unsupported_far"]),
                      str(selected["supported_wrong_id"]), pct(selected["exact_accuracy"])]])
    table(fig, [.085,.603,.83,.169], rows, ["Head","Policy","Exact recall","FAR","Wrong IDs¹","Exact accuracy"],
          [.13,.16,.17,.16,.17,.21])
    figure_notes = ["¹ Accepted supported examples with an incorrect ingredient ID."]
    hints = []
    for name, m in policy["candidates"].items():
        p = m["operating_points"][m["selected_budget"]]
        hints.append(f"{name.upper()} selected {p['method'].replace('_',' ')} at a nominal {100*p['target']:.0f}% budget.")
    fig.text(.086, .576, figure_notes[0], fontsize=8, color=MUTED)
    paragraph(fig, .523, "Selection and the safety margin",
              " ".join(hints) + " Scores and margin choices were selected on reserved calibration groups, then thresholds "
              "were set on a separate group screen. The nominal 5% profile is a diagnostic comparison.")
    paragraph(fig, .361, "What the metric requires",
              "Recall uses every supported title in the denominator and requires the correct ingredient ID. False acceptance "
              "uses unsupported titles and counts any MATCH. Hard title overrides preserve explicit non-food rejection "
              "and supported-family clarification.")
    paragraph(fig, .206, "Evaluation scope",
              f"All {diagnostic['rows']:,} diagnostic examples had been scored in the earlier development study. "
              "The policies were frozen before this comparison. Product labels remain weakly supervised, and the evidence "
              "supports no independent acceptance or activation.")
    return fig


def operating(policy, diagnostic):
    fig = page(2,"Operating points","The same four budgets are compared on the group screen and the exposed diagnostic")
    rows = []
    for name,m in policy["candidates"].items():
        for key,p in m["operating_points"].items():
            audit = diagnostic["models"][name]["operating_points"][key]
            rows.append([name.upper(), f"{100*float(key):.0f}%", pct(p["screen"]["exact_supported_recall"]),
                         pct(p["screen"]["unsupported_far"]), pct(audit["exact_supported_recall"]),
                         pct(audit["unsupported_far"])])
    table(fig,[.085,.445,.83,.324], rows,
          ["Head","Target","Screen recall","Screen FAR","Exposed recall","Exposed FAR"],
          [.13,.13,.185,.17,.20,.185])
    choices = []
    for name,m in policy["candidates"].items():
        s = m["operating_points"][m["selected_budget"]]
        v = diagnostic["models"][name]["operating_points"][m["selected_budget"]]
        lo,hi = v["grouped_uncertainty"]["false_acceptance_95"]
        choices.append(f"{name.upper()} allowed {s['allowed_unsupported_groups']} of {s['unsupported_groups']:,} "
                       f"screen groups. Exposed FAR group-bootstrap interval {pct(lo)} to {pct(hi)}.")
    paragraph(fig,.389,"Group risk screen",
              "Each unsupported product family contributes its maximum eligible score. A one-sided 95% binomial "
              "order statistic sets the group threshold. A row-rate check may tighten it. " + " ".join(choices))
    paragraph(fig,.208,"Numerical reference only",
              "Group screening assumes the screened groups are exchangeable with future cases. The weak development labels "
              "and source shift remain limitations. The independent protocol still applies the 5% ceiling together "
              "with exact accuracy and a paired baseline comparison.")
    return fig


def tradeoff(diagnostic):
    fig = page(3,"The recall–risk trade-off","Curves from the exposed diagnostic describe sensitivity and played no part in selection")
    ax = fig.add_axes([.15,.398,.74,.382])
    for name,results in diagnostic["models"].items():
        color = COLORS[name]
        for title, role, style in (("original score","original_joint_score","--"),("selected score","selected","-")):
            points = results["operating_curves"][role]
            ax.plot([p["unsupported_far"] for p in points], [p["exact_supported_recall"] for p in points],
                    color=color, linestyle=style, label=f"{name.upper()} {title}", linewidth=1.7)
        selected = results["operating_points"][results["selected_budget"]]
        ax.scatter(selected["unsupported_far"],selected["exact_supported_recall"],s=36,color=color,zorder=4)
    ax.axvline(.05, color="#8b513c", linestyle=":", label="Official FAR limit")
    ax.axhline(.80,color="#838f94",linestyle=":",label="80% exact recall goal")
    ax.set_xlim(0., .13)
    ax.set_ylim(0.,1.01)
    ax.xaxis.set_major_formatter(PercentFormatter(1))
    ax.yaxis.set_major_formatter(PercentFormatter(1))
    ax.set_ylabel("Exact supported-ingredient recall", fontsize=9)
    ax.set_xlabel("Unsupported false acceptance", fontsize=9)
    ax.grid(alpha=.22)
    ax.legend(loc="lower right",frameon=False,fontsize=7.5)
    paragraph(fig,.324,"How to interpret the marked points",
              "Markers show the selected frozen configurations. Swept thresholds display where gains are available at a "
              "higher rejection risk. The bands beyond the official maximum are illustrative only.")
    paragraph(fig,.181,"Ranking stays fixed",
              "Every alternative policy receives the same top candidate from each head. Any residual error from choosing the "
              "wrong canonical ID remains outside the scope of threshold selection.")
    return fig


def calibration(policy, diagnostic):
    fig = page(4,"Calibration and ambiguity","Probability checks for exact top-candidate identity, with ASK assessed separately")
    rows = []
    for i,(name,m) in enumerate(policy["candidates"].items()):
        ax = fig.add_axes([.13+.43*i,.498,.322,.277])
        ax.plot([0,1],[0,1],"--",color="#a9b6be",linewidth=1)
        current = diagnostic["models"][name]["reliability"]
        profile = m["operating_points"][m["selected_budget"]]
        for label, key, style,color in (("Original, exposed","original_isotonic","--","#788990"),
                                        ("Selected, exposed","selected","-",COLORS[name])):
            b = current[key]["bins"]
            ax.plot([x["prediction"] for x in b],[x["observed"] for x in b],marker="o",markersize=3,
                    color=color,linestyle=style,label=f"{label}  ECE {current[key]['ece']:.3f}")
        cal = m["screen_reliability"][profile["method"]]
        b = cal["bins"]
        ax.plot([x["prediction"] for x in b],[x["observed"] for x in b],":",color="#ac6b42",linewidth=1.5,
                label=f"Selected, screen  ECE {cal['ece']:.3f}")
        ax.set(xlim=(0,1.02),ylim=(0,1.02),title=name.upper(),xlabel="Predicted probability",ylabel="Exact-ID frequency")
        ax.tick_params(labelsize=7)
        ax.legend(loc="upper left",fontsize=6.5,frameon=False)
        ax.grid(alpha=.2)
        for label,choice in diagnostic["models"][name]["ambiguity_ablation"].items():
            rows.append([name.upper(),label.replace("_"," "),f"{choice['ask_correct']}/{choice['asks']}",
                         str(choice["ask_outputs"]),str(choice["unsupported_asked"])])
    table(fig,[.085,.253,.83,.156],rows,
          ["Head","Ambiguity route","Correct ASK","ASK calls","NO_MATCH to ASK"],[.13,.32,.17,.15,.23])
    paragraph(fig,.194,"Rare ambiguity cases",
              "Separate title guards provide a clarification path. The comparison also applies the original learned ASK cutoff "
              "as an option on rejected titles. Seven observed ASK groups are available in the entire reserved calibration "
              "allocation, so a new learned ASK cutoff would be poorly supported.")
    return fig


def rejections(policy,diagnostic):
    fig = page(5,"Why supported matches failed","The original operating policies rejected many titles whose first-ranked ingredient was correct")
    audit_rows, tuning_rows = [], []
    for name,m in diagnostic["models"].items():
        old,new = m["fallback_rejection_analysis"],m["selected_rejection_analysis"]
        audit_rows.append([name.upper(),f"{old['rejected']:,}",f"{old['correct_proposal_among_rejected']:,}",
                           f"{new['rejected']:,}",f"{new['correct_proposal_among_rejected']:,}"])
        for method,values in policy["candidates"][name]["selection_ablation"]["0.04"].items():
            tuning_rows.append([name.upper(),method.replace("_"," "),pct(values["exact_supported_recall"]),
                                pct(values["unsupported_far"]),str(values["supported_wrong_id"])])
    table(fig,[.085,.659,.83,.112],audit_rows,["Head","Old rejected","Correct first ID","New rejected","Correct first ID"],
          [.13,.20,.235,.20,.235])
    table(fig,[.085,.313,.83,.263],tuning_rows,["Head","Acceptance method","Select recall","Select FAR","Wrong IDs"],
          [.13,.31,.19,.18,.19])
    paragraph(fig,.249,"Class-aware and targeted alternatives",
              "The table shows the method and margin search at the nominal 4% point on selection groups. Class-aware fitting "
              "uses a shared score with shrunk ingredient and parent offsets. A small nonlinear rejection verifier was eligible "
              "only where calibration alone fell short. Neither encoder nor ranking head was altered.")
    paragraph(fig,.128,"Auditable evidence",
              "The policy receipt records the fitter parameters and each screened cutoff. Per-concept counts and both ambiguity "
              "comparisons remain in the aggregate diagnostic evidence.")
    return fig


def render(args):
    policy = json.loads(args.policy.read_bytes())
    audit = json.loads(args.diagnostic.read_bytes())
    if audit["frozen_policy_sha256"] != digest(args.policy):
        raise ValueError("The report must use the scored policy")
    args.out.mkdir(parents=True)
    figures = {
        "overview": intro(policy,audit), "operating-points": operating(policy,audit),
        "recall-risk": tradeoff(audit), "calibration": calibration(policy,audit), "rejection-analysis": rejections(policy,audit),
    }
    pdf_path = args.out/"PLATERA-recall-and-rejection.pdf"
    with PdfPages(pdf_path,metadata={"Title":"PLATERA | Recall and Rejection Optimization",
                                   "Author":"PLATERA Cognitive"}) as pdf:
        for title,fig in figures.items():
            pdf.savefig(fig)
            fig.savefig(args.out/f"{title}.png",dpi=300)
            plt.close(fig)
    write(args.out/"manifest.json",{"policy_sha256":digest(args.policy),"diagnostic_sha256":digest(args.diagnostic),
          "sha256":{file.name:digest(file) for file in args.out.iterdir() if file.is_file()}})


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("policy","diagnostic","out"):
        cli.add_argument(f"--{key}",type=Path,required=True)
    render(cli.parse_args())
