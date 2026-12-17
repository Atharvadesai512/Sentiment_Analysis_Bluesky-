"""Run one independent stage. Never launch future stages while a gate is pending."""
import argparse
import json
from research.common import CONFIG, R, EXP, setup
from research.guard import verify, close, D


def execute(stage,follow=False):
    setup()
    if stage=="gpu-check":
        from research.gpu_check import main
        main()
    elif stage=="status":
        from research.progress import summary
        summary()
    elif stage in ("pilot","benchmark","reproduce"):
        raise RuntimeError("Archived runs are read-only. Use verify or test.")
    elif stage in ("collect","health"):
        from research.sampling import collect,coverage
        verify()
        if D.exists():
            print("Checkpoint D closed. No further requests.")
        elif stage=="collect":
            try:
                collect(CONFIG,follow=follow)
            except Exception as exc:
                from research.monitor import alert
                from research.common import metadata
                alert(R/"data/coverage","loop stopped",type(exc).__name__,metadata())
                raise
        else:
            coverage(CONFIG)
    elif stage=="checkpoint":
        close()
    elif stage=="score":
        from research.scoring import main
        main()
    elif stage=="forecast":
        from research.forecast import main
        main()
    elif stage in ["analyze","report"]:
        from research.analysis.make_tables import build,NEW
        if stage=="report" and not D.exists():
            verify()
            from research.sampling import coverage
            coverage(CONFIG)
            print("Coverage only. Checkpoint D pending.")
            return
        cfg,_=verify(True)
        for variant in ["main"]+[v["name"] for v in cfg["sensitivity"]]:
            if not (NEW/variant/"manifest.json").exists():
                raise RuntimeError("Incomplete forecast run")
            scope="prospective" if variant=="main" else "sensitivity"
            path=build(scope,variant)
            if stage=="report":
                from research.analysis.make_figures import build_figures
                build_figures(path,scope,variant)
            print(path)
    elif stage=="validate":
        from research.validation import main
        main()
    elif stage=="verify":
        print(verify()[1])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices="gpu-check status reproduce pilot benchmark collect health checkpoint score forecast analyze report verify validate".split())
    parser.add_argument("--follow",action="store_true",help="Poll for due samples every 15 minutes until the end.")
    args=parser.parse_args()
    execute(args.stage,args.follow)
