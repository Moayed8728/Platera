"""Render measured training curves and the aggregate final development comparison."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np

from combined_data import digest, write
from report import ACCENT, INK, MUTED, paragraph, table


PALETTE={"ann":"#086a62","dnn":"#416995"}


def figure(page,title,subtitle):
    fig=plt.figure(figsize=(8.27,11.69),facecolor="white")
    fig.text(.075,.951,"PLATERA / PHASE 6 EXPERIMENTAL RECOVERY",color=ACCENT,size=9,weight="bold")
    fig.text(.075,.896,title,color=INK,size=25,weight="bold")
    fig.text(.075,.859,subtitle,color=MUTED,size=9)
    fig.text(.075,.04,"MANUALLY UNADJUDICATED DEVELOPMENT EVIDENCE",color=MUTED,size=8)
    fig.text(.915,.04,f"{page:02d}",color=ACCENT,size=9,ha="right")
    return fig


def rate(a,b):
    return f"{100*a/b:.2f}%" if b else "Unavailable"


def summary(study,cache,results):
    fig=figure(1,"Semantic ingredient matching","ANN and DNN development candidates with a dynamic multilingual ingredient catalogue")
    methods=results["method_results"]
    rows=[]
    for name in ("ann","dnn","hybrid","dense","rapidfuzz","bm25","exact"):
        m=methods[name]
        rows.append([name.upper(),rate(m["correct"],m["total"]),rate(m["macroDecisionF1"],1),
                     rate(m["supportedCorrect"],m["supported"]),rate(m["unsupportedAccepted"],m["unsupported"]),
                     rate(m["askCorrect"],m["ask"])])
    table(fig,[.075,.507,.85,.276],rows,["Method","Exact","Macro F1","Exact MATCH recall","False accept","ASK recall"],
          [.15,.14,.15,.20,.18,.18])
    groups=study["splits"]
    paragraph(fig,.453,"A separate final development comparison",
              f"{groups['fit']:,} fit, {groups['selection']:,} selection and {groups['calibration']:,} calibration rows "
              f"came from the training allocation. Final development holds {results['eligible_rows']:,} retained labels. "
              f"The frozen ontology contains {results['ontology_active']} supported concepts. Of these, "
              f"{results['ontology_validated']} have positive final development evidence.")
    comparison=results["comparisons"]
    strongest=comparison["best_simple"].upper()
    ann,dnn=(comparison["paired_vs_best"][name] for name in ("ann","dnn"))
    paragraph(fig,.303,"Paired development comparison",
              f"The strongest simple method was {strongest}. ANN had {ann['wins']:,} paired wins and {ann['losses']:,} losses "
              f"(p={ann['exactTwoSidedP']:.3g}). DNN had {dnn['wins']:,} wins and {dnn['losses']:,} losses "
              f"(p={dnn['exactTwoSidedP']:.3g}). These exploratory comparisons share the same weakly labeled rows.")
    paragraph(fig,.154,"Independent acceptance pending",
              "An approved independent evaluation still needs its own frozen references, leakage clearance, and authorization. "
              "The previous numerical acceptance requirements remain 80% exact, at most 5% unsupported false acceptance, "
              "and a significant positive paired result against the strongest approved simple baseline.")
    return fig


def learning(study):
    fig=figure(2,"Training and model selection","Loss, exact decision accuracy and macro F1 on fit and internal selection groups")
    for row,family in enumerate(("ann","dnn")):
        trial=study["selected"][family]
        m=study["trials"][trial]
        history=m["history"]
        for col,(field,title) in enumerate((("loss","Joint loss"),("accuracy","Exact decision accuracy"),("macro_f1","Macro decision F1"))):
            ax=fig.add_axes([.10+.286*col,.52-.342*row,.235,.258])
            epochs=[p["epoch"] for p in history]
            for scope,line,color in (("train","-","#798d93"),("selection","-",PALETTE[family])):
                y=[p[scope][field] for p in history]
                ax.plot(epochs,y,line,label=scope.capitalize(),color=color,linewidth=1.65)
            ax.axvline(m["selected_epoch"],color="#a85a36",linestyle=":",linewidth=1)
            ax.set_title(f"{family.upper()} · {title}",fontsize=8.7)
            ax.set_xlabel("Epoch",fontsize=8)
            ax.tick_params(labelsize=8)
            ax.grid(alpha=.20)
            if col==0:
                ax.legend(loc="best",frameon=False,fontsize=8)
    paragraph(fig,.112,"Checkpoint selection",
              "The shared epoch objective combines weighted decision loss and shortlist ranking loss. Selection loss chooses widths, "
              "seed and checkpoint. The final development partition contributes no training or epoch curves.")
    return fig


def confusion(results):
    fig=figure(3,"Decision quality","Confusion matrices and precision/recall on identical retained validation rows")
    methods=results["method_results"]
    for i,family in enumerate(("ann","dnn")):
        ax=fig.add_axes([.14+i*.43,.52,.31,.27])
        z=np.asarray(methods[family]["decisionConfusion"])
        ax.imshow(np.log1p(z),cmap="GnBu")
        for x,y in np.ndindex(z.shape):
            ax.text(y,x,f"{z[x,y]:,}",ha="center",va="center",color="white" if np.log1p(z[x,y])>6 else INK)
        ax.set_xticks(range(3),["MATCH","NO MATCH","ASK"],fontsize=8)
        ax.set_yticks(range(3),["MATCH","NO MATCH","ASK"],fontsize=8)
        ax.set_title(f"{family.upper()} outcome confusion",fontsize=10)
        ax.set_xlabel("Predicted",fontsize=8)
        ax.set_ylabel("Reference",fontsize=8)
    rows=[]
    for family in ("ann","dnn"):
        for name,m in methods[family]["classes"].items():
            rows.append([family.upper(),name,m["support"],rate(m["precision"],1),rate(m["recall"],1),rate(m["f1"],1)])
    table(fig,[.08,.213,.84,.23],rows,["Model","Outcome","Support","Precision","Recall","F1"],
          [.15,.19,.15,.18,.16,.17])
    paragraph(fig,.15,"Decision versus ingredient identity",
              "Outcome confusion combines wrong canonical matches into the MATCH class. Exact decision accuracy and the per-ingredient "
              "results separately require the correct ingredient ID.")
    return fig


def calibration(results):
    fig=figure(4,"Calibration and open-set risk","Confidence and rejection thresholds fitted on reserved training-allocation groups")
    locations=(("reliability","Reliability"),("lossrisk","Risk and coverage"),
               ("roc","ROC · supported versus unsupported"),("precision_recall","Precision–recall · supported"))
    for i,(kind,title) in enumerate(locations):
        ax=fig.add_axes([.12+.43*(i%2),.56-.345*(i//2),.34,.224])
        for family,color in PALETTE.items():
            m=results["method_results"][family]["curves"]
            if kind=="reliability":
                ax.plot([b["mean_confidence"] for b in m[kind]],[b["outcome_accuracy"] for b in m[kind]],"o-",
                        color=color,label=f"{family.upper()}  ECE {m['outcome_ece']:.3f}",markersize=3)
                ax.set_xlabel("Mean outcome confidence",fontsize=8)
                ax.set_ylabel("Outcome correctness",fontsize=8)
            elif kind=="lossrisk":
                points=[p for p in m["risk_coverage"] if p["selective_risk"] is not None]
                ax.plot([p["coverage"] for p in points],[p["selective_risk"] for p in points],color=color,label=family.upper())
                ax.set_xlabel("Accepted share",fontsize=8)
                ax.set_ylabel("Incorrect accepted share",fontsize=8)
            elif kind=="roc":
                ax.plot(m[kind]["fpr"],m[kind]["tpr"],color=color,label=family.upper())
                ax.set_xlabel("False positive rate",fontsize=8)
                ax.set_ylabel("True positive rate",fontsize=8)
            else:
                ax.plot(m[kind]["recall"],m[kind]["precision"],color=color,label=family.upper())
                ax.set_xlabel("Recall",fontsize=8)
                ax.set_ylabel("Precision",fontsize=8)
        if kind in {"reliability","roc"}:
            ax.plot([0,1],[0,1],"--",color="#aab6ba",linewidth=.75)
        ax.set_title(title,fontsize=9)
        ax.legend(frameon=False,fontsize=7,loc="best")
        ax.tick_params(labelsize=7)
        ax.grid(alpha=.2)
    paragraph(fig,.139,"What the curves measure",
              "ROC and precision–recall treat ingredient support as binary. Risk and coverage also require the correct canonical "
              "ingredient on an accepted result. Threshold curves are diagnostics from frozen scores.")
    return fig


def coverage(results,classes):
    fig=figure(5,"Coverage across languages","Small slices show observed support, with no generalization claim")
    methods=results["method_results"]
    rows=[]
    for key in ("en","ms","ms-en","id","other_languages","rare_supported","frequent_supported","challenging_negatives","ambiguous"):
        a,b=(methods[family]["slices"][key] for family in ("ann","dnn"))
        rows.append([key.replace("_"," "),a["total"],a.get("correct",0),b.get("correct",0)])
    table(fig,[.085,.52,.83,.281],rows,["Slice","Reference rows","ANN correct","DNN correct"],[.38,.22,.20,.20])
    ax=fig.add_axes([.12,.233,.77,.213])
    counts=[int(item["validation_support"]) for item in classes]
    ax.hist(counts,bins=np.r_[-.5,.5,2.5,5.5,10.5,20.5,50.5,100.5,max(101.5,max(counts)+.5)],
            color=ACCENT,edgecolor="white")
    ax.set_xscale("symlog",linthresh=3)
    ax.set_xlabel("Positive validation records per ingredient",fontsize=8)
    ax.set_ylabel("Ingredient concepts",fontsize=8)
    ax.grid(axis="y",alpha=.2)
    paragraph(fig,.15,"Coverage precedes ranking",
              f"Hybrid retrieval on supported examples reached {rate(results['retrieval']['recall']['12'],1)} recall at 12. "
              f"Reciprocal rank is {results['retrieval']['mrr_at_12']:.3f}. Counts by class and source are in the machine-readable results.")
    return fig


def workload(cache,study,results):
    fig=figure(6,"Candidate design and cost","Local runtime, classification limits and numerical targets")
    chosen=study["selected"]
    rows=[]
    for name,cfg in study["trials"].items():
        trial=cfg["architecture"]
        rows.append([name," × ".join(map(str,trial["widths"])),f"{trial['lr']:.4g}",
                     len(cfg["history"]),cfg["selected_epoch"],f"{cfg['selection_loss']:.4f}"])
    table(fig,[.085,.57,.83,.231],rows,["Trial","Hidden widths","Start LR","Epochs","Selected","Selection loss"],
          [.18,.22,.14,.13,.14,.19])
    ax=fig.add_axes([.172,.338,.683,.145])
    latency=results["latency"]
    ax.barh(["Warm retrieval p50","Warm retrieval p95","ANN end-to-end p95","DNN end-to-end p95"],
            [latency["p50_ms"],latency["p95_ms"],latency["model"]["ann"]["p95_ms"],
             latency["model"]["dnn"]["p95_ms"]],color=[ACCENT,ACCENT,"#3a7787","#416995"])
    ax.set_xlabel("Milliseconds per title",fontsize=8)
    ax.tick_params(labelsize=7)
    ax.grid(axis="x",alpha=.2)
    h=results["resources"]
    paragraph(fig,.257,"Observed workload",
              f"Frozen E5 {cache['encoder_selection']} plus lexical retrieval feeds the shallow {chosen['ann']} and residual "
              f"{chosen['dnn']} heads. NVIDIA telemetry observed up to {h['max_gpu_c']} °C and {h['peak_vram_mib']:,} MiB VRAM. "
              f"Lowest available RAM was {h['min_available_ram_gib']:.2f} GiB. "
              f"The shared encoder weights are {latency['encoder_weights_bytes']/1024**2:.1f} MiB. ACPI zones are platform readings.")
    paragraph(fig,.139,"Reading the results",
              "Labels were assigned by rules, metadata evidence and frozen semantic corroboration. Shared alias information can "
              "favour lexical baselines. Scarce Malay, mixed-language and genuine ASK rows limit generalization claims. "
              "Development results do not confer runtime activation.")
    return fig


def tradeoff(results):
    fig=figure(7,"Unsupported-product trade-off","Supported correct identification versus unsupported false acceptance")
    ax=fig.add_axes([.13,.407,.76,.349])
    for family,color in PALETTE.items():
        rows=results["method_results"][family]["curves"]["risk_coverage"]
        ax.plot([r["unsupported_false_acceptance"] for r in rows],
                [r["correct_supported_recall"] for r in rows],label=family.upper(),color=color,linewidth=2)
    ax.axvline(.02,linestyle=":",color="#974825",label="Aspirational 2% limit")
    ax.axvline(.05,linestyle="--",color="#97a7aa",label="Official 5% reference")
    ax.set_xlabel("Unsupported products incorrectly accepted")
    ax.set_ylabel("Supported products accepted with the correct ID")
    ax.legend(frameon=False)
    ax.grid(alpha=.2)
    paragraph(fig,.325,"Separate acceptance from matching recall",
              "A model can reduce false acceptance simply by rejecting most titles. The curves display the associated "
              "loss of correct ingredient matches. The selected thresholds were frozen using training-only calibration groups.")
    paragraph(fig,.183,"Deployment boundaries",
              "Recognition IDs are lexical hypotheses. Merchant stock, pantry ownership, recipe eligibility, product forms, "
              "allergen status and substitution consent remain independently verified application facts.")
    return fig


def ledger(cache,archive,bm25):
    fig=figure(8,"Development data and lineage","What reached fitting, final comparison and the shared archived-model slice")
    rows=[]
    for name,title in (("train","Training allocation"),("validation","Final development")):
        stats=cache["results"][name]
        outcomes=stats["outcomes"]
        rows.append([title,*[f"{outcomes.get(key,0):,}" for key in ("MATCH","NO_MATCH","ASK","QUARANTINE")]])
    table(fig,[.085,.663,.83,.127],rows,["Partition","MATCH","NO_MATCH","ASK","Quarantine"],
          [.32,.16,.18,.13,.21])
    paragraph(fig,.61,"Development lineage",
              "The approved combined ZIP contains 397,854 training and 54,458 validation records. Training counts shown "
              "include 256 AI-authored fitting examples. Neither protected records nor previous Windows acquisition "
              "outputs enter training. The protected candidate pool still requires independent exposure clearance.")
    paragraph(fig,.465,"Label eligibility and selection",
              "The fit-derived ontology was frozen before applying the labeling policy to validation. Whole-title evidence, "
              "category agreement and corroborating translated or generic names contribute to weak labels. Frozen E5 evidence "
              "confirmed only the eligible proposals that met its fitting-only confidence screen.")
    if archive:
        rows=[]
        for family in ("ann","dnn"):
            values=archive["results"][family]
            old,new=values["archived"],values["new"]
            comparison=values["paired_new_vs_archived"]
            rows.append([family.upper(),f"{old['total']:,}",rate(old["correct"],old["total"]),
                         rate(new["correct"],new["total"]),f"{comparison['exactTwoSidedP']:.3g}"])
        table(fig,[.085,.22,.83,.117],rows,["Family","Shared rows","Archived","New","Paired p"],
              [.22,.19,.19,.19,.21])
        paragraph(fig,.166,"Archived comparison",
                  "The 48-class slice includes compatible positives and ambiguities plus a deterministic set of unsupported titles. "
                  "Both versions see the same examples. This comparison uses a different population from the full comparison.")
    if bm25:
        m=bm25["results"]
        fig.text(.085,.057,f"Unclipped BM25 sensitivity on final development  {m['correct']:,}/{m['total']:,}  "
                 f"({rate(m['correct'],m['total'])}).",fontsize=8,color=MUTED)
    return fig


def report(args):
    args.out.mkdir()
    study=json.loads((args.study/"study-selection.json").read_bytes())
    cache=json.loads((args.cache/"dataset-manifest.json").read_bytes())
    results=json.loads((args.evaluation/"development-results.json").read_bytes())
    with (args.evaluation/"class-metrics.csv").open(encoding="utf-8",newline="") as stream:
        classes=list(csv.DictReader(stream))
    archive=json.loads(args.archive_result.read_bytes()) if args.archive_result else None
    bm25=json.loads(args.bm25_result.read_bytes()) if args.bm25_result else None
    figures=[summary(study,cache,results),learning(study),confusion(results),calibration(results),
             coverage(results,classes),workload(cache,study,results),tradeoff(results),ledger(cache,archive,bm25)]
    names=("summary","learning-curves","confusion","calibration","class-and-language","architecture-and-latency",
           "rejection-tradeoff","dataset-and-archive")
    with PdfPages(args.out/"PLATERA-combined-semantic-recovery.pdf",metadata={
            "Title":"PLATERA | Combined Semantic Matching Recovery","Author":"PLATERA Cognitive"}) as pdf:
        for name,fig in zip(names,figures,strict=True):
            pdf.savefig(fig)
            fig.savefig(args.out/f"{name}.png",dpi=260)
            plt.close(fig)
    write(args.out/"report-manifest.json",{"results_sha256":digest(args.evaluation/"development-results.json"),
          "sha256":{file.name:digest(file) for file in args.out.iterdir() if file.is_file()}})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("study","cache","evaluation","out"):
        parser.add_argument(f"--{name}",type=Path,required=True)
    parser.add_argument("--archive-result",type=Path)
    parser.add_argument("--bm25-result",type=Path)
    report(parser.parse_args())
