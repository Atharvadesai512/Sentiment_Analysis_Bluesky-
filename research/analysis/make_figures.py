"""Publication figures. Every panel identifies the origin of its target."""
import json
import numpy as np
import pandas as pd
from research.common import R, EXP, CONFIG, manifest, CAVEAT, git, sha
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

NAVY="#12364A"; TEAL="#007A76"; ORANGE="#C14D20"; BLUE="#3269AD"
COLORS=[TEAL,BLUE,ORANGE,"#784997"]
NAMES={"vader":"VADER","roberta":"Twitter RoBERTa","qwen":"Qwen3.5-0.8B",
       "timestral":"Timestral","chronos2":"Chronos-2","ridge":"Ridge","last_value":"Last value"}
plt.rcParams.update({"font.size":10,"axes.spines.top":False,"axes.spines.right":False,
    "axes.edgecolor":"#A1B0B9","text.color":NAVY,"axes.labelcolor":NAVY,"xtick.color":NAVY,"ytick.color":NAVY})


def save(fig,out,title,subtitle,foot):
    fig.text(.04,.955,title,size=16,weight="bold",va="top")
    fig.text(.04,.89,subtitle,size=10,va="top")
    fig.text(.04,.03,foot+"   |   "+CAVEAT,size=8,color="#475966")
    fig.savefig(out,dpi=165,facecolor="white",metadata={"Description":foot+" "+CAVEAT,"git_commit":git("rev-parse","HEAD"),"config_sha256":sha(CONFIG),"seed":"42"})
    plt.close(fig)


def pipeline(out,target=12):
    fig=plt.figure(figsize=(11,4.8))
    ax=fig.add_axes([.02,.08,.96,.72])
    ax.axis("off")
    def box(x,y,w,h,title,sub,color):
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.012,rounding_size=0.02",
                                   ec=color,fc=color+"0B",lw=1.2))
        ax.text(x+w/2,y+h*.67,title,weight="bold",ha="center",color=color,fontsize=11)
        ax.text(x+w/2,y+h*.27,sub,ha="center",va="center",fontsize=9)
    def arrow(x,y,a,b):
        ax.annotate("",(a,b),(x,y),arrowprops=dict(arrowstyle="->",color=NAVY,lw=1.3))
    box(.035,.32,.19,.35,"Sample hourly","First UTC minute\nTime, then URI",NAVY)
    for y,k,c in [(.6,6,ORANGE),(.08,12,TEAL)]:
        box(.31,y,.22,.29,str(k)+" posts per hour","24 past sentiment scores",c)
        box(.615,y,.14,.29,"Forecast","Next sampled hour",c)
        arrow(.24,.49,.295,y+.14)
        arrow(.545,y+.14,.60,y+.14)
        arrow(.77,y+.14,.825,.49)
    box(.84,.32,.125,.35,"One target",f"Same {target} posts\nper classifier",NAVY)
    save(fig,out,"Only input sample size changes","Both histories use the same 24 hours. The six posts are a subset of the twelve.","Shared-target design")


def panels(folder,out,scope,variant):
    tbl=pd.read_csv(folder/"table3.csv")
    days=pd.read_csv(folder/"daily_differences.csv")
    if "mae" not in tbl:
        return
    for topic,g in tbl.groupby("topic"):
        labels=list(g.classifier.unique())
        methods=list(g.method.unique())
        fig,axes=plt.subplots(1,len(labels),figsize=(11.6,5.6),squeeze=False,sharey=True)
        fig.subplots_adjust(left=.13,right=.94,top=.72,bottom=.19,wspace=.24)
        for ax,c in zip(axes[0],labels):
            a=g[g.classifier==c].pivot(index="method",columns="posts",values="normalized").loc[methods]
            y=np.arange(len(a))
            for arm,off,color in [(6,-.17,ORANGE),(12,.17,TEAL)]:
                bars=ax.barh(y+off,a[arm],height=.31,label=f"{arm} posts",color=color)
                ax.bar_label(bars,fmt="%.4f",padding=4,fontsize=8)
            ax.set_yticks(y,[NAMES[m] for m in methods])
            ax.set_xlim(0,max(.001,a.max().max()*1.4))
            ax.set_title(NAMES[c],weight="bold")
            ax.set_xlabel("MAE / target SD")
        axes[0,0].invert_yaxis()
        fig.legend(*axes[0,0].get_legend_handles_labels(),loc="lower center",ncol=2,frameon=False,bbox_to_anchor=(.5,.055))
        note=f"{scope.capitalize()}  /  {variant}  /  {topic}  /  {int(g.n.iloc[0])} matched hours"
        save(fig,out/f"fig3_{topic}.png","Forecast error by input sample size",
             "Lower is better. A missing bar indicates an undefined scale.",note)
        sub=days[days.topic==topic]
        dates=sorted(sub.day.unique())
        fig,axes=plt.subplots(1,len(labels),figsize=(11.6,max(5.6,.29*len(dates)+2.3)),sharex=False,sharey=True,squeeze=False)
        fig.subplots_adjust(left=.17,right=.96,top=.73,bottom=.19,wspace=.12)
        for ax,c in zip(axes[0],labels):
            ax.axvline(0,color=NAVY,lw=.9)
            for j,m in enumerate(methods):
                vals=sub[(sub.classifier==c)&(sub.method==m)].set_index("day").loc[dates]
                ax.scatter(vals.difference,np.arange(len(dates))+.155*(j-1.5),color=COLORS[j],s=31,label=NAMES[m])
            ax.set_title(NAMES[c],weight="bold")
            ax.grid(axis="x",alpha=.13)
            ax.set_yticks(range(len(dates)),[f"{d[5:]}   (n={int(vals.loc[d,'n'])})" for d in dates])
            ax.set_xlabel("MAE at 6 minus MAE at 12")
        axes[0,0].invert_yaxis()
        fig.legend(*axes[0,0].get_legend_handles_labels(),loc="lower center",ncol=4,frameon=False,bbox_to_anchor=(.5,.055))
        save(fig,out/f"fig2_{topic}.png","Does a larger sample help every day?",
             "Positive differences favor twelve posts. Each dot is an average over matched forecast hours on one UTC date.",note)


def heatmap(file,out,foot):
    df=pd.read_csv(file)
    grid=df.pivot(index="topic",columns="hour_utc",values="share12").sort_index()
    fig,ax=plt.subplots(figsize=(11.6,max(5,.35*len(grid)+2.4)))
    fig.subplots_adjust(left=.12,right=.97,top=.77,bottom=.19)
    img=ax.imshow(grid,cmap="GnBu",vmin=0,vmax=1,aspect="auto")
    ax.set_xticks(np.arange(24),[f"{h:02}" for h in range(24)],fontsize=8)
    ax.set_yticks(range(len(grid)),grid.index)
    ax.set_xlabel("Hour of day (UTC)")
    fig.colorbar(img,ax=ax,pad=.025,format=matplotlib.ticker.PercentFormatter(1))
    save(fig,out,"Coverage by query and hour of day",
         "Share of sampled minutes with at least twelve usable posts. Darker cells indicate more consistent coverage.",foot)


def build_figures(folder,scope,variant):
    if scope=="exploratory":
        raise RuntimeError("Archived figures are read-only")
    out=R/"results/figures"/scope/variant
    out.mkdir(exist_ok=True,parents=True)
    pipeline(out/"fig1_pipeline.png",{"target8":8,"target16":16}.get(variant,12))
    panels(folder,out,scope,variant)
    pilot=scope=="exploratory"
    coverage=EXP/"pilot_coverage" if pilot else R/"data/coverage"
    if (coverage/"time_of_day.csv").exists():
        heatmap(coverage/"time_of_day.csv",out/"fig4_coverage.png",
                "Coverage pilot, Dec 11–15, 2026" if pilot else "Frozen study coverage")
    manifest(out,R/"audit_config.json" if pilot else CONFIG,scope=scope,variant=variant,
             coverage_config="pilot_config.json" if pilot else "protocol_config.yaml")
