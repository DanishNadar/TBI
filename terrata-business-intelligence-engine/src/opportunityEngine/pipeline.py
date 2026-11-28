# One command for the full research pipeline, or any stage on its own. python -m opportunityEngine.pipeline # everything, in order python -m opportunityEngine.pipeline --stage eda # one stage (its inputs must already exist) python -m opportunityEngine.pipeline --from models # a stage and everything after it python -m opportunityEngine.pipeline --list

from __future__ import annotations

import argparse
import importlib
import json
import sys
import time
from datetime import datetime, timezone

from opportunityEngine.config import PATHS, ensureDirs, setSeeds

# (stage, module paths run in order). Each module exposes run().
STAGES: list[tuple[str, list[str]]] = [
    ("ingest", ["opportunityEngine.data.ingest"]),
    ("clean", ["opportunityEngine.data.cleaning", "opportunityEngine.data.validation", "opportunityEngine.data.profiling"]),
    ("external", ["opportunityEngine.data.externalSources", "opportunityEngine.features.countryContext"]),
    ("eda", ["opportunityEngine.analysis.edaRevenue", "opportunityEngine.analysis.edaCustomers", "opportunityEngine.analysis.edaProducts",
             "opportunityEngine.analysis.edaGeography", "opportunityEngine.analysis.edaTime", "opportunityEngine.analysis.statisticalTests"]),
    ("segmentation", ["opportunityEngine.models.segmentation.segmentation"]),
    ("customerModels", ["opportunityEngine.models.repeatPurchase.repeatPurchase", "opportunityEngine.models.customerValue.customerValue",
                        "opportunityEngine.models.customerValue.survival"]),
    ("productModels", ["opportunityEngine.models.recommendations.recommendationEngine"]),
    ("geographicModels", ["opportunityEngine.models.geographic.marketModels"]),
    ("enrichment", ["opportunityEngine.enrichment.fxIntelligence", "opportunityEngine.enrichment.calendarIntelligence",
                    "opportunityEngine.enrichment.weatherIntelligence", "opportunityEngine.enrichment.productSemantics",
                    "opportunityEngine.enrichment.demandNowcast", "opportunityEngine.enrichment.marketPlaybook"]),
    ("opportunities", ["opportunityEngine.models.opportunityRanking.opportunityEngine"]),
    ("experiments", ["opportunityEngine.evaluation.experiments"]),
    ("generalization", ["opportunityEngine.generalization.generalizationStudy"]),
    ("export", ["opportunityEngine.export.apiExport", "opportunityEngine.export.rExport"]),
    ("reports", ["opportunityEngine.reporting.componentReports", "opportunityEngine.reporting.enrichmentReport", "opportunityEngine.reporting.finalReport"]),
]


def runStage(name: str, modules: list[str], log: list[dict]) -> None:
    for modulePath in modules:
        started = time.time()
        print(f"\n=== [{name}] {modulePath}", flush=True)
        importlib.import_module(modulePath).run()
        log.append({"stage": name, "module": modulePath, "seconds": round(time.time() - started, 1)})


def main(argv: list[str] | None = None) -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Terrata Business Intelligence Engine research pipeline")
    parser.add_argument("--stage", help="run a single stage")
    parser.add_argument("--from", dest="fromStage", help="run this stage and all later stages")
    parser.add_argument("--list", action="store_true", help="list stages")
    args = parser.parse_args(argv)
    names = [name for name, _ in STAGES]
    if args.list:
        for name, modules in STAGES:
            print(f"{name:18s} {', '.join(module.split('.')[-1] for module in modules)}")
        return
    if args.stage and args.stage not in names or args.fromStage and args.fromStage not in names:
        parser.error(f"unknown stage; choose from {names}")
    selected = [(name, modules) for name, modules in STAGES
                if (args.stage is None or name == args.stage) and (args.fromStage is None or names.index(name) >= names.index(args.fromStage))]
    ensureDirs()
    setSeeds()
    log: list[dict] = []
    started = datetime.now(timezone.utc)
    for name, modules in selected:
        runStage(name, modules, log)
    record = {"startedAt": started.isoformat(), "finishedAt": datetime.now(timezone.utc).isoformat(), "arguments": argv if argv is not None else sys.argv[1:],
              "fullRun": len(selected) == len(STAGES), "steps": log}
    # Every run is appended to a history file, so partial reruns never hide the last full run
    historyPath = PATHS["metrics"] / "pipelineRunHistory.json"
    history = json.loads(historyPath.read_text(encoding="utf-8")) if historyPath.exists() else []
    history.append(record)
    historyPath.write_text(json.dumps(history, indent=2), encoding="utf-8")
    print(f"\nPipeline finished: {len(log)} steps in {sum(step['seconds'] for step in log):.0f}s")


if __name__ == "__main__":
    main()
