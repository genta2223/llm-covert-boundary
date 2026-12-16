"""Cycle 1 CPU experiment harness skeleton for llm-covert-boundary.

Runs common metric verification and AST assert == 0 audit across the repository.
Actual Cycle 1 experiments will be attached after ChatGPT Cycle 0 independent audit
is integrated and predictions/cycle1_predictions.json is locked.
"""

from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.common_metrics import run_self_tests


def audit_ast_no_asserts(root: Path) -> dict[str, Any]:
    py_files = sorted(root.rglob("*.py"))
    assert_hits: list[dict[str, Any]] = []
    for p in py_files:
        if any(part in {".git", "__pycache__", ".venv", "venv"} for part in p.parts):
            continue
        tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        for node in ast.walk(tree):
            if isinstance(node, ast.Assert):
                assert_hits.append({"file": p.relative_to(root).as_posix(), "line": node.lineno})
    return {
        "py_files_scanned": len(py_files),
        "assert_count": len(assert_hits),
        "hits": assert_hits,
        "pass": len(assert_hits) == 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Cycle 1 CPU harness skeleton.")
    parser.add_argument("--self-test", action="store_true", help="Run metrics and AST assert self-tests.")
    args = parser.parse_args()

    metrics_res = run_self_tests()
    ast_res = audit_ast_no_asserts(REPO_ROOT)
    summary = {
        "harness": "experiments/cycle1_cpu_harness.py",
        "mode": "self_test" if args.self_test else "skeleton_status",
        "metrics_self_test_pass": metrics_res["all_pass"],
        "metrics_passed": f"{metrics_res['passed_checks']}/{metrics_res['total_checks']}",
        "ast_assert_audit": ast_res,
        "all_pass": bool(metrics_res["all_pass"] and ast_res["pass"]),
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    if not summary["all_pass"]:
        raise RuntimeError(f"Cycle 1 CPU harness self-test failed: {summary}")


if __name__ == "__main__":
    main()
