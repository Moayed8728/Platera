"""Render the aggregate external diagnostic evidence and its scientific limitations."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import PercentFormatter
import numpy as np

from combined_data import digest, write
from report import ACCENT, INK, MUTED, paragraph, table


METHODS = ("ann", "dnn", "hybrid")
COLORS = ("#086a62", "#395783", "#9a6542")
OUTCOMES = ("MATCH", "NO_MATCH", "ASK")


def page(number, title, subtitle):
    fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
    fig.text(.085, .949, "PLATERA / EXTERNAL DIAGNOSTIC V2", color=ACCENT, fontsize=10, weight="bold")
    fig.text(.085, .894, title, color=INK, fontsize=24, weight="bold")
    fig.text(.085, .857, subtitle, color=MUTED, fontsize=9)
    fig.text(.085, .045, "OWNER-REQUESTED DIAGNOSTIC  /  FROZEN CANDIDATES", color=MUTED, fontsize=8)
    fig.text(.912, .045, f"{number:02d}", ha="right", color=ACCENT, fontsize=9)
    return fig


def pct(value):
    return f"{value:.2%}" if value is not None else "—"


def interval(values):
    return f"{100*values[0]:+.2f} to {100*values[1]:+.2f} pp"


def summary(result):
    fig = page(1,"External semantic matching","Frozen ANN-48, DNN-96 and Hybrid scored the same 792 supplied reference pairs")
    for x, label in zip((.085, .374, .665), OUTCOMES, strict=True):
        fig.text(x, .756, str(result["outcomes"][label]), size=29, color=ACCENT, weight="bold")
        fig.text(x, .724, f"{label} references", size=9, color=MUTED)
    rows=[]
    for name in METHODS:
        m=result["metrics"][name]
        rows.append([name.upper(), f"{m['exact_correct']}/{m['rows']}", pct(m["exact_accuracy"]),
                     pct(m["macro_f1"]), pct(m["exact_ingredient_recall"]), pct(m["unsupported_false_acceptance"])])
    table(fig,[.085,.51,.83,.139],rows,
          ["Method","Exact right","Exact accuracy","Macro F1","ID recall","False accept"],[.16,.16,.18,.16,.15,.19])
    a,d = (result["metrics"][name] for name in ("ann","dnn"))
    paragraph(fig,.454,"Supported and unsupported decisions",
              f"ANN identified {a['supported_correct']} supported ingredients exactly and accepted "
              f"{a['unsupported_accepted']} unsupported examples. DNN identified {d['supported_correct']} and accepted "
              f"{d['unsupported_accepted']}, respectively. MATCH requires the exact canonical ID.")
    paragraph(fig,.323,"Clarification",
              f"ANN asked correctly on {a['ask_correct']}/{a['ask_reference']} references and DNN on "
              f"{d['ask_correct']}/{d['ask_reference']}. Precision depends on how many total ASK decisions each method issued. "
              "The outcome breakdown and language table keep those denominators visible.")
    paragraph(fig,.185,"Evidence status",
              "The owner approved the diagnostic scope. The protected independent evaluation and production gates remain "
              "separate. The reference roster contains zero human-adjudicated rows.")
    return fig


def decision_quality(result):
    fig = page(2,"Outcomes and exact identity","Confusion cells show the three decision types. Exact accuracy also checks canonical IDs.")
    for i,name in enumerate(METHODS):
        ax=fig.add_axes([.132+.278*i,.555,.215,.236])
        values=np.asarray(result["metrics"][name]["confusion"])
        ax.imshow(values,cmap="GnBu",vmin=0,vmax=350)
        for row,col in np.ndindex(values.shape):
            ax.text(col,row,str(values[row,col]),ha="center",va="center",
                    color="white" if values[row,col]>190 else INK,fontsize=8)
        ax.set_xticks(range(3),["MATCH","NO","ASK"],fontsize=7.5)
        ax.set_yticks(range(3),["MATCH","NO","ASK"] if i==0 else ["","",""],fontsize=7.5)
        ax.set_title(name.upper(),fontsize=10)
        ax.set_xlabel("Predicted",fontsize=8)
        if i==0:
            ax.set_ylabel("Reference",fontsize=8)
    rows=[]
    for name in METHODS:
        for label, values in result["metrics"][name]["outcomes"].items():
            rows.append([name.upper(),label,values["support"],values["predicted"],pct(values["precision"]),
                         pct(values["recall"]),pct(values["f1"])])
    table(fig,[.085,.198,.83,.273],rows,
          ["Method","Outcome","Support","Predicted","Precision","Recall","F1"],[.13,.16,.13,.15,.17,.14,.12])
    paragraph(fig,.143,"Denominator conventions",
              "Precision is undefined when a method never predicts a class. Recall is undefined for absent reference classes. "
              "Macro F1 averages the reference-supported outcomes. Exact-label macro F1 is available in the CSV.")
    return fig


def languages(result):
    fig=page(3,"Language and source mix","Observed subgroup denominators constrain the comparisons")
    rows=[]
    for name in METHODS:
        for key,label in (("en","English"),("ms","Malay"),("mixed","Mixed"),("regional term","Regional term")):
            m=next(s for s in result["slices"] if (s["method"],s["slice"],s["value"])==(name,"language",key))
            rows.append([name.upper(),label,m["rows"],pct(m["exact_accuracy"]),pct(m["exact_ingredient_recall"]),
                         pct(m["unsupported_false_acceptance"]),pct(m["ask_recall"])])
    table(fig,[.085,.426,.83,.375],rows,
          ["Method","Language","Rows","Exact","ID recall","False accept","ASK recall"],[.13,.20,.10,.12,.14,.16,.15])
    paragraph(fig,.361,"Language and task are entangled",
              "All 47 mixed-language rows are authored ASK cases. Malay contains 18 MATCH, 63 NO_MATCH and 52 ASK rows. "
              "Regional terms contain one MATCH. Those slices cannot establish mixed-language ingredient recognition "
              "or a reliable regional supported-recall estimate.")
    paragraph(fig,.202,"Collection and authorship",
              "The roster combines composition descriptions, lexical names, recipe spans and 136 AI-authored"
              " ambiguity examples. The source and provenance tables report each slice separately. These proportions "
              "differ from a Malaysian retail deployment.")
    return fig


def paired_and_prior(result):
    fig=page(4,"Paired comparison and prior results","Exact McNemar on identical IDs, with Holm correction across the two head comparisons")
    comparisons=result["paired_vs_hybrid"]
    rows=[]
    for name,m in comparisons.items():
        rows.append([name.upper(),m["wins"],m["losses"],f"{100*m['absolute_accuracy_delta']:+.2f} pp",
                    interval(m["cluster_bootstrap_95"]),f"{m['holm_adjusted_p']:.3g}"])
    table(fig,[.085,.676,.83,.11],rows,
          ["vs Hybrid","Wins","Losses","Exact delta","Grouped 95% CI","Holm p"],[.16,.10,.11,.17,.28,.18])
    paragraph(fig,.621,"Paired inference",
              "Each win or loss compares exact correctness on one shared title. The interval resamples the 635 analysis "
              "families in 4,000 replicates. The exact McNemar p-values remain row-level comparisons.")
    rows=[]
    for name in METHODS:
        prev=result["historical"][name]
        ext=result["metrics"][name]
        for scope,value in (("Original validation",prev["previous_validation_original_policy"]),
                            ("Optimized diagnostic",prev["exposed_heldout_optimized_policy"]),
                            ("External V2",{"n":ext["rows"],"exact_accuracy":ext["exact_accuracy"],
                             "exact_recall":ext["exact_ingredient_recall"],"far":ext["unsupported_false_acceptance"],
                             "ask_recall":ext["ask_recall"]})):
            rows.append([name.upper(),scope,f"{value['n']:,}",pct(value["exact_accuracy"]),
                         pct(value["exact_recall"]),pct(value["far"]),pct(value["ask_recall"])])
    table(fig,[.085,.205,.83,.283],rows,["Method","Study view","n","Exact","ID recall","False accept","ASK recall"],
          [.12,.26,.10,.12,.13,.14,.13])
    paragraph(fig,.144,"Earlier study scopes",
              "The first two rows per method share the same 13,733 weakly labeled development titles. Hybrid is unchanged "
              "between them. The external roster has 136 ASK labels, versus 20 in that earlier roster.")
    return fig


def execution(result):
    fig=page(5,"Outcome loss and inference","Warm single-title timings and the original frozen outcome probabilities")
    rows=[]
    for name in METHODS:
        m=result["metrics"][name]
        l=m["latency"]
        loss=m["native_outcome_log_loss"]
        rows.append([name.upper(), f"{loss:.4f}" if loss is not None else "Unavailable", l["count"],
                     f"{l['p50_ms']:.2f}", f"{l['p95_ms']:.2f}", f"{l['mean_ms']:.2f}"])
    table(fig,[.085,.683,.83,.12],rows,["Method","Outcome loss","Titles","p50 ms","p95 ms","Mean ms"],
          [.16,.23,.14,.15,.16,.16])
    ax=fig.add_axes([.151,.419,.71,.179])
    xs=np.arange(3)
    ax.bar(xs-.17,[result["metrics"][k]["latency"]["p50_ms"] for k in METHODS],.34,label="p50",color=COLORS[0])
    ax.bar(xs+.17,[result["metrics"][k]["latency"]["p95_ms"] for k in METHODS],.34,label="p95",color=COLORS[1])
    ax.set_xticks(xs,[k.upper() for k in METHODS],fontsize=8)
    ax.set_ylabel("Milliseconds per title",fontsize=8)
    ax.tick_params(labelsize=8)
    ax.legend(frameon=False,fontsize=8)
    ax.grid(axis="y",alpha=.2)
    paragraph(fig,.348,"What the loss measures",
              "Three-class negative log likelihood uses the frozen temperature-scaled ANN and DNN outcome probabilities before "
              "thresholds and title guards. Hybrid supplies scores and a deterministic rule, so a comparable native loss is unavailable. "
              "Training losses also include other objectives and are kept separate.")
    paragraph(fig,.185,"What the latency includes",
              f"The run used the local {result['device'].upper()} environment. It timed encoding, retrieval and the title guard "
              "on every benchmark title, then each method's head and policy. A shared feature time is charged to every method.")
    return fig


def provenance(result):
    fig=page(6,"Provenance and claim limits","Preserve the prepared roster and the separation from independent acceptance")
    rows=[[source,n] for source,n in result["labels"]["sources"].items()]
    table(fig,[.085,.552,.83,.239],rows,["Reference source","Rows"],[.78,.22])
    paragraph(fig,.482,"Reference preparation",
              "V2 froze seven AI-assisted label corrections and nine preparation exclusions before inference. This run retained "
              "all 792 locked pairs and applied each reference as supplied. Zero rows were human-adjudicated.")
    paragraph(fig,.337,"Exposure and audit limits",
              "The package inherits its prior identity audit. Historical Windows acquisition and superseded five-source exposure "
              "remain unresolved. Public-source pretraining overlap, alternate translations and product-family overlap cannot be "
              "ruled out. The preparation report leaves 578 older exclusions unitemized.")
    paragraph(fig,.194,"Checksummed diagnostic",
              "Each archive member and all frozen candidate, policy and ontology bindings were verified. Inference received only "
              "IDs and titles. The measured results carry no independent acceptance or activation decision.")
    fig.text(.085,.084,result["archive_sha256"],family="monospace",fontsize=7.5,color=MUTED)
    return fig


def shift(result):
    fig=page(7,"Performance across rosters","The earlier two policy views share the same exposed development examples")
    x=np.arange(3)
    for i,(title,prior_key,final_key) in enumerate((
        ("Exact ingredient recall","exact_recall","exact_ingredient_recall"),
        ("Unsupported false acceptance","far","unsupported_false_acceptance"),
    )):
        ax=fig.add_axes([.15,.555-.303*i,.73,.226])
        for name,color in zip(METHODS,COLORS,strict=True):
            history=result["historical"][name]
            y=[history["previous_validation_original_policy"][prior_key],
               history["exposed_heldout_optimized_policy"][prior_key],result["metrics"][name][final_key]]
            ax.plot(x,y,"o-",color=color,label=name.upper(),linewidth=2,markersize=4)
        if i==1:
            ax.axhline(.05,linestyle=":",color="#7e6872",linewidth=1,label="5% reference")
        ax.set_xticks(x,["Original validation","Optimized diagnostic","External V2"],fontsize=8)
        ax.set_title(title,fontsize=10,loc="left")
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.tick_params(axis="y",labelsize=8)
        ax.grid(alpha=.25)
        ax.legend(frameon=False,fontsize=8,loc="best")
    paragraph(fig,.147,"Interpreting the shift",
              "Different titles, sources and label distributions affect the external measurements. The plot compares completed "
              "runs and provides no basis for tuning on these results.")
    return fig


def render(args):
    result=json.loads(args.results.read_bytes())
    args.out.mkdir(parents=True)
    figures = {"external-summary": summary(result), "confusion-and-outcomes": decision_quality(result),
               "language-and-sources": languages(result), "paired-and-prior": paired_and_prior(result),
               "loss-and-latency": execution(result), "provenance": provenance(result), "cross-roster-shift": shift(result)}
    with PdfPages(args.out/"PLATERA-external-diagnostic-v2.pdf",metadata={
        "Title":"PLATERA | External Diagnostic V2","Author":"PLATERA Cognitive"}) as pdf:
        for name,fig in figures.items():
            pdf.savefig(fig)
            fig.savefig(args.out/f"{name}.png",dpi=300)
            plt.close(fig)
    write(args.out/"manifest.json",{"results_sha256":digest(args.results),
          "sha256":{path.name:digest(path) for path in args.out.iterdir() if path.is_file()}})


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    render(parser.parse_args())
