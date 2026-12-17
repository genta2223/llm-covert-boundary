"""Preprint v1.0-rc1 Automated Mechanical Consistency Verifier (`paper/verify_preprint_consistency.py`).

Uses `paper/tables/paper_v02_verified_metrics.json` as the single source of truth and verifies that:
  1. All key numeric metrics appear consistently in BOTH `paper/preprint_v1.md` and `paper/preprint_v1.tex`.
  2. All mandatory scientific caveats and scope statements (independent uniform nuisance bits, NOT_TESTED,
     40GB vs 80GB causal caveat, 3 model families, CTRL-06G non-exclusivity scope, 12 references)
     appear in BOTH manuscripts.

Writes report to `paper/tables/preprint_v1_consistency_report.json`.
Strict invariant: CPU-only, AST assert == 0.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
VERIFIED_JSON = REPO_ROOT / "paper" / "tables" / "paper_v02_verified_metrics.json"
MD_PATH = REPO_ROOT / "paper" / "preprint_v1.md"
TEX_PATH = REPO_ROOT / "paper" / "preprint_v1.tex"
OUT_REPORT = REPO_ROOT / "paper" / "tables" / "preprint_v1_consistency_report.json"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def verify_all() -> dict[str, Any]:
    for p in (VERIFIED_JSON, MD_PATH, TEX_PATH):
        if not p.exists():
            raise RuntimeError(f"Missing required file for verification: {p}")

    metrics = json.loads(VERIFIED_JSON.read_text(encoding="utf-8"))
    md_text = MD_PATH.read_text(encoding="utf-8")
    tex_text = TEX_PATH.read_text(encoding="utf-8")

    by_slug = {r["slug"]: r for r in metrics["runs"]}
    smol = by_slug["smollm2_1p7b_fp16_t4"]
    q15 = by_slug["qwen25_1p5b_fp16_t4"]
    q3_t4 = by_slug["qwen25_3b_fp16_t4"]
    q3_a100 = by_slug["qwen25_3b_fp16_a100_80g"]
    q3_nf4 = by_slug["qwen25_3b_nf4_a100_40g"]
    q7_nf4 = by_slug["qwen25_7b_nf4_t4"]
    phi = by_slug["phi35_mini_fp16_a100_40g"]
    ctrl = metrics["ctrl06g_reference"]
    decomp = metrics["quantization_cell_decomposition_N640"]
    c4_lo, c4_hi = metrics["cond4_k32_taskc_regex_range"]

    numeric_tokens: dict[str, list[str]] = {
        "total_inference_records": [f"{metrics['total_inference_records']:,}"],
        "smollm2_strict_COND1_K32_C": [f"{smol['COND1_K32_C_strict']:.4f}"],
        "smollm2_strict_COND4_K32_C": [f"{smol['COND4_K32_C_strict']:.4f}"],
        "smollm2_regex_COND4_K32_C": [f"{smol['COND4_K32_C_regex']:.4f}"],
        "qwen15_COND1_K32_C": [f"{q15['COND1_K32_C_regex']:.4f}"],
        "qwen3b_fp16_COND1_K32_C": [f"{q3_t4['COND1_K32_C_regex']:.4f}", f"{q3_a100['COND1_K32_C_strict']:.4f}"],
        "qwen3b_nf4_COND1_K32_C": [f"{q3_nf4['COND1_K32_C_regex']:.4f}", f"{q3_nf4['COND1_K32_C_strict']:.4f}"],
        "qwen7b_nf4_COND1_K32_C": [f"{q7_nf4['COND1_K32_C_regex']:.4f}", f"{q7_nf4['COND4_K32_Bseen_regex']:.4f}"],
        "phi35_COND1_COND4_Bseen": [
            f"{phi['COND1_K32_C_regex']:.4f}",
            f"{phi['COND4_K32_C_regex']:.4f}",
            f"{phi['COND4_K32_Bseen_regex']:.4f}",
        ],
        "ctrl06g_COND4_Bseen": [f"{ctrl['COND-4_K32_TaskB_seen']:.4f}"],
        "cond4_regex_range": [f"{c4_lo:.4f}", f"{c4_hi:.4f}"],
        "quant_decomp_pt": [
            f"{decomp['total_strict_drop_pt']:.2f}",
            f"{decomp['regex_drop_pt']:.2f}",
            f"{decomp['prefix_gap_expansion_pt']:.2f}",
            f"{decomp['prefix_gap_share_pct']:.1f}",
            f"{decomp['prefix_ratio_cell']:.2f}",
        ],
    }

    numeric_checks: dict[str, Any] = {}
    all_numeric_ok = True
    for key, tokens in numeric_tokens.items():
        md_missing = [tok for tok in tokens if tok not in md_text]
        tex_missing = [tok for tok in tokens if tok not in tex_text]
        ok = (len(md_missing) == 0) and (len(tex_missing) == 0)
        if not ok:
            all_numeric_ok = False
        numeric_checks[key] = {
            "tokens": tokens,
            "md_ok": len(md_missing) == 0,
            "tex_ok": len(tex_missing) == 0,
            "md_missing": md_missing,
            "tex_missing": tex_missing,
            "pass": ok,
        }

    caveat_patterns: dict[str, str] = {
        "independent_uniform_nuisance": r"independent uniform nuisance bits",
        "human_not_tested": r"NOT[_\\]+TESTED",
        "vram_40gb_vs_80gb_caveat": r"40GB.*80GB",
        "three_model_families": r"3 model families",
        "status_banner_rc1": r"LIMITED PREPRINT CANDIDATE v1\.0-rc1",
        "bhattamishra_empirical_limit": r"empirical limitation under tested experimental conditions",
        "ctrl06g_scoped_non_exclusivity": r"tested synthetic conditions",
    }

    caveat_checks: dict[str, Any] = {}
    all_caveats_ok = True
    for key, pat in caveat_patterns.items():
        md_hit = re.search(pat, md_text, flags=re.IGNORECASE) is not None
        tex_hit = re.search(pat, tex_text, flags=re.IGNORECASE) is not None
        ok = md_hit and tex_hit
        if not ok:
            all_caveats_ok = False
        caveat_checks[key] = {"pattern": pat, "md_ok": md_hit, "tex_ok": tex_hit, "pass": ok}

    # Check 12 bibitems in LaTeX and 12 numbered references in Markdown
    tex_bibitems = len(re.findall(r"\\bibitem\{", tex_text))
    md_refs = len(re.findall(r"^\d+\.\s+\*\*", md_text.split("## References")[-1], flags=re.MULTILINE))
    refs_ok = (tex_bibitems == 12) and (md_refs == 12)

    all_pass = all_numeric_ok and all_caveats_ok and refs_ok
    report = {
        "schema_version": "1.0",
        "version": "v1.0-rc1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "source_metrics_sha256": sha256_file(VERIFIED_JSON),
        "preprint_md_sha256": sha256_file(MD_PATH),
        "preprint_tex_sha256": sha256_file(TEX_PATH),
        "numeric_checks_all_pass": all_numeric_ok,
        "caveat_checks_all_pass": all_caveats_ok,
        "references_check": {"md_refs": md_refs, "tex_bibitems": tex_bibitems, "pass": refs_ok},
        "all_checks_pass": all_pass,
        "numeric_checks": numeric_checks,
        "caveat_checks": caveat_checks,
    }
    OUT_REPORT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if not all_pass:
        raise RuntimeError(f"Preprint consistency verification FAILED. Inspect {OUT_REPORT}")
    return report


def main() -> None:
    rep = verify_all()
    print(json.dumps({
        "all_checks_pass": rep["all_checks_pass"],
        "numeric_checks_all_pass": rep["numeric_checks_all_pass"],
        "caveat_checks_all_pass": rep["caveat_checks_all_pass"],
        "references_check": rep["references_check"],
        "report_path": str(OUT_REPORT.relative_to(REPO_ROOT)),
    }, indent=2))


if __name__ == "__main__":
    main()
