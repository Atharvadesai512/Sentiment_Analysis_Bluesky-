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
    elif stage=="pilot":
        from research.sampling import collect,PILOT
        collect(PILOT)
    elif stage=="benchmark":
        from research.benchmark_study import main
        main()
    elif stage in ("collect","health"):
        from research.sampling import collect,coverage
        verify()
        if D.exists():
            verify(True)
            print("Checkpoint D closed. No further requests.")
        elif stage=="collect":
            collect(CONFIG,follow=follow)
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
        tasks=[("exploratory","main")]
        if D.exists():
            verify(True)
            for variant in ("main","strict20","target8"):
                if not (NEW/variant/"manifest.json").exists():
                    raise RuntimeError("Incomplete forecast run")
                tasks.append(("prospective",variant))
        for scope,variant in tasks:
            path=build(scope,variant)
            if stage=="report":
                from research.analysis.make_figures import build_figures
                build_figures(path,scope,variant)
            print(path)
    elif stage=="validate":
        from research.benchmark_study import validate_optional
        validate_optional()
    elif stage=="verify":
        print(verify()[1])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage",choices="gpu-check status pilot benchmark collect health checkpoint score forecast analyze report verify validate".split())
    parser.add_argument("--follow",action="store_true",help="Poll for due samples every 15 minutes until the end.")
    args=parser.parse_args()
    execute(args.stage,args.follow)
