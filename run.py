"""Cross-platform task runner (same targets as the Makefile, for machines without make).

    python run.py data | nightly | eval | export | app | demo | test | all
"""
import subprocess
import sys

PY = sys.executable
TASKS = {
    "data": [[PY, "-m", "generator.run"]],
    "nightly": [[PY, "-m", "pipeline.nightly", "--variants", "A,B,C,D"]],
    "eval": [[PY, "-c", "from eval.manual_audit import build_sample; build_sample()"], [PY, "-m", "eval.report"]],
    "export": [[PY, "-m", "pipeline.export_web"]],
    "test": [[PY, "-m", "pytest", "-q"]],
    "app": [[PY, "-m", "http.server", "8765", "--directory", "web"]],
}
TASKS["all"] = TASKS["data"] + TASKS["nightly"] + TASKS["eval"] + TASKS["export"] + TASKS["test"]
TASKS["demo"] = TASKS["eval"] + TASKS["export"] + TASKS["app"]

if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "all"
    for cmd in TASKS[target]:
        print("$", " ".join(cmd[1:]))
        if subprocess.call(cmd) != 0:
            sys.exit(1)
