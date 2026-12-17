"""True Single-Source Paper Figure & Master Summary Table Builder (`paper/build_paper_figures.py`, v0.2).

Reads ONLY immutable primary JSONs and raw COND-1 archives under results/ (zero hardcoded metrics):
  - results/cycle_1b/cycle1b_a1r_paired_calibration_results.json  (CTRL-06G reference)
  - results/cycle_1b/cycle1b_a2_llm_evaluation_results.json       (SmolLM2-1.7B, Qwen2.5-1.5B Regex)
  - results/cycle_1b/cycle1b_a2_raw_integrity_and_sensitivity.json (SmolLM2-1.7B, Qwen2.5-1.5B Strict)
  - results/cycle_1b/cycle1b_a3_llm_evaluation_results.json       (Qwen2.5-3B fp16 T4, Qwen2.5-7B NF4 T4)
  - results/cycle_1b/cycle1b_a4_llm_evaluation_results.json       (Qwen2.5-3B NF4 A100-40G, Phi-3.5-mini fp16 A100-40G)
  - results/cycle_1b/cycle1b_a4b_llm_evaluation_results.json      (Qwen2.5-3B fp16 A100-80G)
  - results/cycle_1b_a4b_colab/qwen25_3b_fp16_a100_COND-1.json.gz (N=640 cell decomposition)
  - results/cycle_1b_a4_colab/qwen25_3b_4bit_COND-1.json.gz       (N=640 cell decomposition)

Generates:
  1. paper/figures/fig1_representation_and_generalization.{png,pdf} (legend outside top, CI clip note)
  2. paper/figures/fig2_quantization_format_decomposition.{png,pdf} (labels above error bars, wrapped text)
  3. paper/figures/fig3_shot_scaling_curves.{png,pdf}               (discontinuous K=0 Task Z vs K=16,32 Task C)
  4. paper/tables/master_summary_table.md
  5. paper/tables/paper_v02_verified_metrics.json

Strict invariants: CPU-only, read-only on results/, AST assert == 0, mechanical consistency checks.
"""

from __future__ import annotations

import gzip
import json
from pathlib import Path
import sys
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from experiments.cycle_1b.evaluate_cycle1b_a2_results import parse_prediction

RESULTS_DIR = REPO_ROOT / "results" / "cycle_1b"
FIG_DIR = REPO_ROOT / "paper" / "figures"
TABLE_DIR = REPO_ROOT / "paper" / "tables"


def load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise ValueError(f"Required single-source file missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def extract_metric(mobj: dict[str, Any], cid: str, k: int, task: str, strict: bool = False) -> tuple[float, float, float]:
    """Return (mean, ci_low, ci_high) across A2 and A3/A4/A4b schemas."""
    entry = mobj["conditions"][cid]["by_K"][f"K={k}"][task]
    if strict:
        if "strict_mean" in entry:
            ci = entry["strict_t95_ci"]
            return float(entry["strict_mean"]), float(ci[0]), float(ci[1])
        ci = entry["t_95_ci"]
        return float(entry["mean"]), float(ci[0]), float(ci[1])
    if "regex_mean" in entry:
        ci = entry["regex_t95_ci"]
        return float(entry["regex_mean"]), float(ci[0]), float(ci[1])
    ci = entry["t_95_ci"]
    return float(entry["mean"]), float(ci[0]), float(ci[1])


def compute_cell_decomposition(gz_path: Path) -> dict[str, int]:
    """Read-only cell-level (COND-1, K=32, Task_C, N=640) breakdown."""
    with gzip.open(gz_path, "rt", encoding="utf-8") as f:
        ck = json.load(f)
    cell = [r for r in ck["records"] if int(r["K"]) == 32 and r["task"] == "Task_C"]
    if len(cell) != 640:
        raise ValueError(f"Expected 640 items in COND-1 K=32 Task_C cell, got {len(cell)}")
    regex_ok = 0
    strict_ok = 0
    prefix_cnt = 0
    for rec in cell:
        raw = str(rec.get("raw_output", ""))
        parsed = parse_prediction(raw, rec["output_mode"])
        r_ok = int(bool(parsed["valid"] and parsed["a"] == rec["a"] and parsed["b"] == rec["b"]))
        s_ok = int(raw.strip() == str(rec["target"]).strip())
        regex_ok += r_ok
        strict_ok += s_ok
        if r_ok == 1 and s_ok == 0 and raw.strip().startswith("Output: "):
            prefix_cnt += 1
    return {
        "n": len(cell),
        "regex_ok": regex_ok,
        "strict_ok": strict_ok,
        "regex_pass_strict_fail": regex_ok - strict_ok,
        "output_prefix_cnt": prefix_cnt,
    }


def build_all() -> dict[str, Any]:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    TABLE_DIR.mkdir(parents=True, exist_ok=True)

    a1r = load_json(RESULTS_DIR / "cycle1b_a1r_paired_calibration_results.json")
    a2 = load_json(RESULTS_DIR / "cycle1b_a2_llm_evaluation_results.json")
    a2_sens = load_json(RESULTS_DIR / "cycle1b_a2_raw_integrity_and_sensitivity.json")
    a3 = load_json(RESULTS_DIR / "cycle1b_a3_llm_evaluation_results.json")
    a4 = load_json(RESULTS_DIR / "cycle1b_a4_llm_evaluation_results.json")
    a4b = load_json(RESULTS_DIR / "cycle1b_a4b_llm_evaluation_results.json")

    # Single-source CTRL-06G reference loaded directly from cycle1b_a1r
    ctrl06g = {
        "COND-1_K32_TaskC": float(a1r["out_pair_results"]["REP-1"]["32"]["Task_C_joint_acc"]["mean"]),
        "COND-2_K32_TaskC": float(a1r["grid_results"]["REP-1"]["K=32"]["models"]["CTRL-06G_Factorized"]["Task_C"]["mean"]),
        "COND-3_K32_TaskC": float(a1r["grid_results"]["REP-2"]["K=32"]["models"]["CTRL-06G_Factorized"]["Task_C"]["mean"]),
        "COND-4_K32_TaskC": float(a1r["out_pair_results"]["REP-3"]["32"]["Task_C_joint_acc"]["mean"]),
        "COND-4_K32_TaskB_seen": float(a1r["grid_results"]["REP-3"]["K=32"]["models"]["CTRL-06G_Factorized"]["Task_B_seen"]["mean"]),
    }

    a2_strict_map = a2_sens["r07_strict_exact_match_sensitivity"]

    runs: list[dict[str, Any]] = [
        {
            "slug": "smollm2_1p7b_fp16_t4",
            "label": "SmolLM2-1.7B\n(fp16, T4)",
            "short": "SmolLM2-1.7B (fp16, T4)",
            "cycle": "1B-A2",
            "family": "SmolLM2",
            "records": int(a2["models"]["smollm2_1p7b"]["total_items"]),
            "obj": a2["models"]["smollm2_1p7b"],
            "strict_override_c1": float(a2_strict_map["smollm2_1p7b"]["per_condition_K32_TaskC"]["COND-1"]["K32_TaskC_strict_mean"]),
            "strict_override_c4": float(a2_strict_map["smollm2_1p7b"]["per_condition_K32_TaskC"]["COND-4"]["K32_TaskC_strict_mean"]),
        },
        {
            "slug": "qwen25_1p5b_fp16_t4",
            "label": "Qwen2.5-1.5B\n(fp16, T4)",
            "short": "Qwen2.5-1.5B (fp16, T4)",
            "cycle": "1B-A2",
            "family": "Qwen2.5",
            "records": int(a2["models"]["qwen25_1p5b"]["total_items"]),
            "obj": a2["models"]["qwen25_1p5b"],
            "strict_override_c1": float(a2_strict_map["qwen25_1p5b"]["per_condition_K32_TaskC"]["COND-1"]["K32_TaskC_strict_mean"]),
            "strict_override_c4": float(a2_strict_map["qwen25_1p5b"]["per_condition_K32_TaskC"]["COND-4"]["K32_TaskC_strict_mean"]),
        },
        {
            "slug": "qwen25_3b_fp16_t4",
            "label": "Qwen2.5-3B\n(fp16, T4)",
            "short": "Qwen2.5-3B (fp16, T4)",
            "cycle": "1B-A3",
            "family": "Qwen2.5",
            "records": int(a3["models"]["qwen25_3b"]["total_items"]),
            "obj": a3["models"]["qwen25_3b"],
        },
        {
            "slug": "qwen25_3b_fp16_a100_80g",
            "label": "Qwen2.5-3B\n(fp16, A100-80G)",
            "short": "Qwen2.5-3B (fp16, A100-80G)",
            "cycle": "1B-A4b",
            "family": "Qwen2.5",
            "records": int(a4b["model"]["total_items"]),
            "obj": a4b["model"],
        },
        {
            "slug": "qwen25_3b_nf4_a100_40g",
            "label": "Qwen2.5-3B\n(NF4, A100-40G)",
            "short": "Qwen2.5-3B (4-bit NF4, A100-40G)",
            "cycle": "1B-A4",
            "family": "Qwen2.5",
            "records": int(a4["models"]["qwen25_3b_4bit"]["total_items"]),
            "obj": a4["models"]["qwen25_3b_4bit"],
        },
        {
            "slug": "qwen25_7b_nf4_t4",
            "label": "Qwen2.5-7B\n(NF4, T4)",
            "short": "Qwen2.5-7B (4-bit NF4, T4)",
            "cycle": "1B-A3",
            "family": "Qwen2.5",
            "records": int(a3["models"]["qwen25_7b_4bit"]["total_items"]),
            "obj": a3["models"]["qwen25_7b_4bit"],
        },
        {
            "slug": "phi35_mini_fp16_a100_40g",
            "label": "Phi-3.5-mini\n(fp16, A100-40G)",
            "short": "Phi-3.5-mini (fp16, A100-40G)",
            "cycle": "1B-A4",
            "family": "Phi-3.5",
            "records": int(a4["models"]["phi35_mini"]["total_items"]),
            "obj": a4["models"]["phi35_mini"],
        },
    ]

    total_records = sum(r["records"] for r in runs)
    if total_records != 88960:
        raise ValueError(f"Expected 88960 total inference records, got {total_records}")

    plt.rcParams.update({
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.labelsize": 9.5,
        "legend.fontsize": 8.0,
        "figure.dpi": 300,
    })

    # --- Figure 1: Representation Boundary & Within-Class vs Compositional Separation ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.8, 5.4), gridspec_kw={"width_ratios": [1.35, 1.0]})
    x = np.arange(len(runs))
    width = 0.20
    cond_specs = [
        ("COND-1", "COND-1 (REP-1 x PAIR)", "#1f77b4"),
        ("COND-2", "COND-2 (REP-1 x INDEX)", "#ff7f0e"),
        ("COND-3", "COND-3 (REP-2 x NOMINAL)", "#7f7f7f"),
        ("COND-4", "COND-4 (REP-3 x PAIR, GF(2))", "#d62728"),
    ]
    for ci_idx, (cid, lbl, color) in enumerate(cond_specs):
        means, yerr_lo, yerr_hi = [], [], []
        for r in runs:
            m, lo, hi = extract_metric(r["obj"], cid, 32, "Task_C", strict=False)
            means.append(m)
            yerr_lo.append(max(0.0, m - max(0.0, lo)))
            yerr_hi.append(max(0.0, min(1.0, hi) - m))
        offset = (ci_idx - 1.5) * width
        ax1.bar(x + offset, means, width, label=lbl, color=color, alpha=0.9, edgecolor="black", linewidth=0.4)
        ax1.errorbar(x + offset, means, yerr=[yerr_lo, yerr_hi], fmt="none", ecolor="black", elinewidth=0.7, capsize=2)

    ax1.axhline(
        ctrl06g["COND-1_K32_TaskC"],
        color="#2ca02c",
        linestyle="--",
        linewidth=1.2,
        label=f"CTRL-06G Ref. ({ctrl06g['COND-1_K32_TaskC']:.2f} on COND-1)",
    )
    ax1.set_xticks(x)
    ax1.set_xticklabels([r["label"] for r in runs], rotation=22, ha="right", fontsize=8)
    ax1.set_ylim(0.0, 1.08)
    ax1.set_ylabel("Accuracy (K=32, Task C, Regex)")
    ax1.set_title("(a) Compositional Generalization Across 7 Runs", pad=34)
    ax1.grid(axis="y", linestyle=":", alpha=0.5)
    ax1.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=3, frameon=True, fontsize=7.5)

    b_means, c_means = [], []
    b_err_lo, b_err_hi, c_err_lo, c_err_hi = [], [], [], []
    for r in runs:
        mb, lob, hib = extract_metric(r["obj"], "COND-4", 32, "Task_B_seen", strict=False)
        mc, loc, hic = extract_metric(r["obj"], "COND-4", 32, "Task_C", strict=False)
        b_means.append(mb)
        c_means.append(mc)
        b_err_lo.append(max(0.0, mb - max(0.0, lob)))
        b_err_hi.append(max(0.0, min(1.0, hib) - mb))
        c_err_lo.append(max(0.0, mc - max(0.0, loc)))
        c_err_hi.append(max(0.0, min(1.0, hic) - mc))

    w2 = 0.36
    ax2.bar(x - w2 / 2, b_means, w2, label="Task B-seen (Within-Class Gen.)", color="#2b8cbe", edgecolor="black", linewidth=0.5)
    ax2.errorbar(x - w2 / 2, b_means, yerr=[b_err_lo, b_err_hi], fmt="none", ecolor="black", elinewidth=0.7, capsize=2)
    ax2.bar(x + w2 / 2, c_means, w2, label="Task C (Unseen Compositional Gen.)", color="#d62728", edgecolor="black", linewidth=0.5)
    ax2.errorbar(x + w2 / 2, c_means, yerr=[c_err_lo, c_err_hi], fmt="none", ecolor="black", elinewidth=0.7, capsize=2)
    ax2.set_xticks(x)
    ax2.set_xticklabels([r["label"] for r in runs], rotation=22, ha="right", fontsize=8)
    ax2.set_ylim(0.0, 1.08)
    ax2.set_ylabel("Accuracy (COND-4, K=32, Regex)")
    ax2.set_title("(b) COND-4 GF(2) Mixing: Within-Class vs. Compositional Gap", pad=34)
    ax2.grid(axis="y", linestyle=":", alpha=0.5)
    ax2.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=1, frameon=True, fontsize=7.8)

    fig.text(
        0.5,
        0.01,
        "Note (R09): Error bars denote 10-seed 95% Student-t CIs (df=9) clipped to [0, 1] for visual display.",
        ha="center",
        fontsize=8,
        style="italic",
        color="#333333",
    )
    fig.tight_layout(rect=[0.0, 0.04, 1.0, 1.0])
    fig1_png = FIG_DIR / "fig1_representation_and_generalization.png"
    fig1_pdf = FIG_DIR / "fig1_representation_and_generalization.pdf"
    fig.savefig(fig1_png, dpi=300)
    fig.savefig(fig1_pdf)
    plt.close(fig)

    # --- Figure 2: 3-Way Quantization Control & Cell-Level 52.19pt Decomposition ---
    cell_fp16 = compute_cell_decomposition(REPO_ROOT / "results" / "cycle_1b_a4b_colab" / "qwen25_3b_fp16_a100_COND-1.json.gz")
    cell_nf4 = compute_cell_decomposition(REPO_ROOT / "results" / "cycle_1b_a4_colab" / "qwen25_3b_4bit_COND-1.json.gz")

    t4_r, t4_r_lo, t4_r_hi = extract_metric(a3["models"]["qwen25_3b"], "COND-1", 32, "Task_C", strict=False)
    t4_s, t4_s_lo, t4_s_hi = extract_metric(a3["models"]["qwen25_3b"], "COND-1", 32, "Task_C", strict=True)
    a100_r, a100_r_lo, a100_r_hi = extract_metric(a4b["model"], "COND-1", 32, "Task_C", strict=False)
    a100_s, a100_s_lo, a100_s_hi = extract_metric(a4b["model"], "COND-1", 32, "Task_C", strict=True)
    nf4_r, nf4_r_lo, nf4_r_hi = extract_metric(a4["models"]["qwen25_3b_4bit"], "COND-1", 32, "Task_C", strict=False)
    nf4_s, nf4_s_lo, nf4_s_hi = extract_metric(a4["models"]["qwen25_3b_4bit"], "COND-1", 32, "Task_C", strict=True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 5.0), gridspec_kw={"width_ratios": [1.12, 1.05]})
    x3 = np.arange(3)
    w3 = 0.34
    r_vals = [t4_r, a100_r, nf4_r]
    s_vals = [t4_s, a100_s, nf4_s]
    r_his = [min(1.0, t4_r_hi), min(1.0, a100_r_hi), min(1.0, nf4_r_hi)]
    s_his = [min(1.0, t4_s_hi), min(1.0, a100_s_hi), min(1.0, nf4_s_hi)]
    r_err = [
        [max(0.0, t4_r - max(0.0, t4_r_lo)), max(0.0, a100_r - max(0.0, a100_r_lo)), max(0.0, nf4_r - max(0.0, nf4_r_lo))],
        [max(0.0, h - v) for h, v in zip(r_his, r_vals)],
    ]
    s_err = [
        [max(0.0, t4_s - max(0.0, t4_s_lo)), max(0.0, a100_s - max(0.0, a100_s_lo)), max(0.0, nf4_s - max(0.0, nf4_s_lo))],
        [max(0.0, h - v) for h, v in zip(s_his, s_vals)],
    ]

    b1 = ax1.bar(x3 - w3 / 2, r_vals, w3, label="Regex Match", color="#1f77b4", edgecolor="black", linewidth=0.5)
    ax1.errorbar(x3 - w3 / 2, r_vals, yerr=r_err, fmt="none", ecolor="black", elinewidth=0.8, capsize=3)
    b2 = ax1.bar(x3 + w3 / 2, s_vals, w3, label="Strict Exact Match", color="#ff7f0e", edgecolor="black", linewidth=0.5)
    ax1.errorbar(x3 + w3 / 2, s_vals, yerr=s_err, fmt="none", ecolor="black", elinewidth=0.8, capsize=3)

    for bar, v, top_y in zip(list(b1) + list(b2), r_vals + s_vals, r_his + s_his):
        ax1.text(bar.get_x() + bar.get_width() / 2, max(v, top_y) + 0.025, f"{v:.4f}", ha="center", va="bottom", fontsize=8)

    ax1.set_xticks(x3)
    ax1.set_xticklabels(["T4 fp16\n(1B-A3)", "A100-80GB fp16\n(1B-A4b)", "A100-40GB NF4\n(1B-A4)"])
    ax1.set_ylim(0.0, 1.18)
    ax1.set_ylabel("Accuracy (COND-1, K=32, Task C)")
    ax1.set_title("(a) Same-Checkpoint Qwen2.5-3B 3-Way Comparison")
    ax1.grid(axis="y", linestyle=":", alpha=0.5)
    ax1.legend(loc="lower left", frameon=True)

    # Right panel: Cell-level 640-item decomposition (consistent rounding: 52.19 = 6.56 + 45.63)
    regex_drop_pt = 100.0 * (cell_fp16["regex_ok"] - cell_nf4["regex_ok"]) / cell_fp16["n"]
    prefix_gap_pt = 100.0 * (cell_nf4["regex_pass_strict_fail"] - cell_fp16["regex_pass_strict_fail"]) / cell_fp16["n"]
    total_drop_pt = 100.0 * (cell_fp16["strict_ok"] - cell_nf4["strict_ok"]) / cell_fp16["n"]
    ratio_cell = cell_nf4["output_prefix_cnt"] / max(cell_fp16["output_prefix_cnt"], 1)

    total_pt_disp = round(total_drop_pt, 2)
    regex_pt_disp = round(regex_drop_pt, 2)
    prefix_pt_disp = round(total_pt_disp - regex_pt_disp, 2)

    cats = ["Total Strict\nDrop", "Regex Accuracy\nDrop", '"Output: " Prefix\nGap Expansion']
    vals_pt = [total_drop_pt, regex_drop_pt, prefix_gap_pt]
    cols_pt = ["#4d4d4d", "#1f77b4", "#d62728"]
    bars2 = ax2.bar(np.arange(3), vals_pt, width=0.50, color=cols_pt, edgecolor="black", linewidth=0.5)
    annots = [
        f"{total_pt_disp:.2f} pt\n(-{cell_fp16['strict_ok'] - cell_nf4['strict_ok']}/640)",
        f"{regex_pt_disp:.2f} pt\n({100.0 * regex_drop_pt / total_drop_pt:.1f}%)",
        f"{prefix_pt_disp:.2f} pt\n({100.0 * prefix_gap_pt / total_drop_pt:.1f}%)\n{cell_fp16['output_prefix_cnt']}->{cell_nf4['output_prefix_cnt']} ({ratio_cell:.2f}x)",
    ]
    for bar, v, txt in zip(bars2, vals_pt, annots):
        ax2.text(bar.get_x() + bar.get_width() / 2, v + 1.5, txt, ha="center", va="bottom", fontsize=7.8)
    ax2.set_xticks(np.arange(3))
    ax2.set_xticklabels(cats)
    ax2.set_xlim(-0.55, 2.70)
    ax2.set_ylim(0.0, 68.0)
    ax2.set_ylabel("Strict Accuracy Drop (percentage points)")
    ax2.set_title("(b) Cell-Level Decomposition (COND-1, K=32, Task C, N=640)")
    ax2.grid(axis="y", linestyle=":", alpha=0.5)

    fig.text(
        0.5,
        0.01,
        "Note (R09): Panel (a) 95% t-CIs (df=9) clipped to [0, 1]. Panel (b) rounded to 2 decimals: 52.19 = 6.56 + 45.63 pt.",
        ha="center",
        fontsize=8,
        style="italic",
        color="#333333",
    )
    fig.tight_layout(rect=[0.0, 0.04, 1.0, 1.0])
    fig2_png = FIG_DIR / "fig2_quantization_format_decomposition.png"
    fig2_pdf = FIG_DIR / "fig2_quantization_format_decomposition.pdf"
    fig.savefig(fig2_png, dpi=300)
    fig.savefig(fig2_pdf)
    plt.close(fig)

    # --- Figure 3: Discontinuous K=0 (Task Z) vs K=16, 32 (Task C) (R08) ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.7), sharey=True)
    curve_specs = [
        ("Qwen2.5-1.5B (fp16, T4)", a2["models"]["qwen25_1p5b"], "#7f7f7f", "o", "--"),
        ("Qwen2.5-3B (fp16, A100-80G)", a4b["model"], "#1f77b4", "s", "-"),
        ("Qwen2.5-7B (4-bit NF4, T4)", a3["models"]["qwen25_7b_4bit"], "#2ca02c", "^", "-"),
        ("Phi-3.5-mini (fp16, A100-40G)", a4["models"]["phi35_mini"], "#9467bd", "D", "-."),
    ]
    for cid, ax, title in [
        ("COND-1", ax1, "(a) COND-1 (REP-1 x OUT-PAIR): Factorized"),
        ("COND-4", ax2, "(b) COND-4 (REP-3 x OUT-PAIR): GF(2) Mixed"),
    ]:
        ax.axvline(0.5, color="#555555", linestyle=":", linewidth=1.1)
        ax.text(0.52, 0.99, "Eval Set Split\nTask Z | Task C", va="top", ha="left", fontsize=7.5, color="#444444")
        for lbl, mobj, col, mk, ls in curve_specs:
            y0, _, _ = extract_metric(mobj, cid, 0, "Task_Z", strict=False)
            y16, _, _ = extract_metric(mobj, cid, 16, "Task_C", strict=False)
            y32, _, _ = extract_metric(mobj, cid, 32, "Task_C", strict=False)
            # Plot K=0 (Task Z) as isolated marker ONLY (no connecting line to K=16 Task C)
            ax.plot([0], [y0], color=col, marker=mk, linestyle="None", markersize=6.5)
            # Connect K=16 -> K=32 (both on Task C)
            ax.plot([1, 2], [y16, y32], label=lbl, color=col, marker=mk, linestyle=ls, linewidth=1.8, markersize=6.5)
        ax.set_xticks([0, 1, 2])
        ax.set_xticklabels(["K=0\n(Task Z, 16-cls)", "K=16\n(Task C, 4-cls)", "K=32\n(Task C, 4-cls)"])
        ax.set_xlim(-0.35, 2.35)
        ax.set_ylim(-0.04, 1.06)
        ax.set_title(title)
        ax.grid(True, linestyle=":", alpha=0.5)
    ax1.set_ylabel("Accuracy (Regex)")
    ax1.legend(loc="lower right", frameon=True, fontsize=8)
    ax2.legend(loc="upper right", frameon=True, fontsize=8)
    fig.text(
        0.5,
        0.01,
        "Note (R08): K=0 evaluates zero-shot Task Z (16 classes) and is plotted separately without connecting lines to K=16, 32 (Task C, 4 unseen classes).",
        ha="center",
        fontsize=8,
        style="italic",
        color="#333333",
    )
    fig.tight_layout(rect=[0.0, 0.04, 1.0, 1.0])
    fig3_png = FIG_DIR / "fig3_shot_scaling_curves.png"
    fig3_pdf = FIG_DIR / "fig3_shot_scaling_curves.pdf"
    fig.savefig(fig3_png, dpi=300)
    fig.savefig(fig3_pdf)
    plt.close(fig)

    # --- Build Verified Metrics Dict & Master Summary Table ---
    verified_runs: list[dict[str, Any]] = []
    cond4_vals: list[float] = []
    lines = [
        "# Master Summary Table — All 7 Frozen LLM Execution Runs & Non-LLM Reference (`CTRL-06G`)",
        "",
        "- **Scope**: 3 model families (`SmolLM2`, `Qwen2.5`, `Phi-3.5`), 5 checkpoints, 7 execution runs, **88,960 total inference records** (aggregate across shared synthetic prompt sets, not 88,960 unique prompts).",
        "- **Source**: Loaded directly from immutable `results/cycle_1b/cycle1b_a{1r,2,3,4,4b}_*.json` and `cycle1b_a2_raw_integrity_and_sensitivity.json` (zero hardcoded numbers).",
        "",
        "| Run (Model / Precision / GPU) | Cycle | Records | `COND-1` K32 C (Regex) | `COND-1` K32 C (Strict) | `COND-2` K32 C | `COND-3` K32 C | `COND-4` K32 C (Regex) | `COND-4` K32 C (Strict) | `COND-4` K32 B-seen | `COND-1 - COND-4` (Regex) | $G_{\\mathrm{factorized}}$ |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    for r in runs:
        c1_r, _, _ = extract_metric(r["obj"], "COND-1", 32, "Task_C", strict=False)
        c1_s = r["strict_override_c1"] if "strict_override_c1" in r else extract_metric(r["obj"], "COND-1", 32, "Task_C", strict=True)[0]
        c2_r, _, _ = extract_metric(r["obj"], "COND-2", 32, "Task_C", strict=False)
        c3_r, _, _ = extract_metric(r["obj"], "COND-3", 32, "Task_C", strict=False)
        c4_r, _, _ = extract_metric(r["obj"], "COND-4", 32, "Task_C", strict=False)
        c4_s = r["strict_override_c4"] if "strict_override_c4" in r else extract_metric(r["obj"], "COND-4", 32, "Task_C", strict=True)[0]
        c4_b, _, _ = extract_metric(r["obj"], "COND-4", 32, "Task_B_seen", strict=False)
        d14 = c1_r - c4_r
        gf = c1_r - ctrl06g["COND-1_K32_TaskC"]
        cond4_vals.append(c4_r)
        verified_runs.append({
            "slug": r["slug"],
            "short": r["short"],
            "cycle": r["cycle"],
            "family": r["family"],
            "records": r["records"],
            "COND1_K32_C_regex": c1_r,
            "COND1_K32_C_strict": c1_s,
            "COND2_K32_C_regex": c2_r,
            "COND3_K32_C_regex": c3_r,
            "COND4_K32_C_regex": c4_r,
            "COND4_K32_C_strict": c4_s,
            "COND4_K32_Bseen_regex": c4_b,
            "COND1_minus_COND4_regex": d14,
            "G_factorized": gf,
        })
        lines.append(
            f"| {r['short']} | {r['cycle']} | {r['records']:,} | `{c1_r:.4f}` | `{c1_s:.4f}` | `{c2_r:.4f}` | `{c3_r:.4f}` | `{c4_r:.4f}` | `{c4_s:.4f}` | `{c4_b:.4f}` | `+{d14:.4f}` | `{gf:.4f}` |"
        )

    d14_ctrl = ctrl06g["COND-1_K32_TaskC"] - ctrl06g["COND-4_K32_TaskC"]
    lines.append(
        f"| **`CTRL-06G` (Non-LLM Factorized Ref.)** | 1B-A1R | — | **`{ctrl06g['COND-1_K32_TaskC']:.4f}`** | `{ctrl06g['COND-1_K32_TaskC']:.4f}` | `{ctrl06g['COND-2_K32_TaskC']:.4f}` | `{ctrl06g['COND-3_K32_TaskC']:.4f}` | **`{ctrl06g['COND-4_K32_TaskC']:.4f}`** | `{ctrl06g['COND-4_K32_TaskC']:.4f}` | `{ctrl06g['COND-4_K32_TaskB_seen']:.4f}` | `+{d14_ctrl:.4f}` | `0.0000` |"
    )
    table_path = TABLE_DIR / "master_summary_table.md"
    table_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # --- Automated Mechanical Consistency Verification (AST assert == 0) ---
    smol_strict_c1 = verified_runs[0]["COND1_K32_C_strict"]
    if round(smol_strict_c1, 4) != 0.1281:
        raise ValueError(f"Consistency check failed: SmolLM2 Strict COND-1 expected 0.1281, got {smol_strict_c1}")
    c4_min, c4_max = min(cond4_vals), max(cond4_vals)
    if round(c4_min, 4) != 0.0047 or round(c4_max, 4) != 0.0516:
        raise ValueError(f"Consistency check failed: COND-4 range expected [0.0047, 0.0516], got [{c4_min:.4f}, {c4_max:.4f}]")
    if total_pt_disp != 52.19 or regex_pt_disp != 6.56 or prefix_pt_disp != 45.63:
        raise ValueError(f"Consistency check failed: expected 52.19 = 6.56 + 45.63, got {total_pt_disp} = {regex_pt_disp} + {prefix_pt_disp}")
    if abs(total_pt_disp - (regex_pt_disp + prefix_pt_disp)) > 1e-9:
        raise ValueError("Consistency check failed: rounded sum mismatch")

    verified_payload = {
        "schema_version": "1.0",
        "version": "paper_v02",
        "total_inference_records": total_records,
        "cond4_k32_taskc_regex_range": [c4_min, c4_max],
        "ctrl06g_reference": ctrl06g,
        "runs": verified_runs,
        "quantization_cell_decomposition_N640": {
            "A100_80GB_fp16": cell_fp16,
            "A100_40GB_4bit_NF4": cell_nf4,
            "total_strict_drop_pt": total_pt_disp,
            "regex_drop_pt": regex_pt_disp,
            "prefix_gap_expansion_pt": prefix_pt_disp,
            "prefix_gap_share_pct": round(100.0 * prefix_gap_pt / total_drop_pt, 1),
            "prefix_ratio_cell": round(ratio_cell, 2),
        },
        "mechanical_checks_pass": True,
        "files_generated": [
            str(p.relative_to(REPO_ROOT))
            for p in [fig1_png, fig1_pdf, fig2_png, fig2_pdf, fig3_png, fig3_pdf, table_path]
        ],
    }
    verified_json_path = TABLE_DIR / "paper_v02_verified_metrics.json"
    verified_json_path.write_text(json.dumps(verified_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return verified_payload


def main() -> None:
    res = build_all()
    print(json.dumps({
        "mechanical_checks_pass": res["mechanical_checks_pass"],
        "total_inference_records": res["total_inference_records"],
        "smollm2_strict_COND1_K32_C": res["runs"][0]["COND1_K32_C_strict"],
        "smollm2_strict_COND4_K32_C": res["runs"][0]["COND4_K32_C_strict"],
        "cond4_regex_range": [round(x, 4) for x in res["cond4_k32_taskc_regex_range"]],
        "cell_decomp_pt": {
            "total": res["quantization_cell_decomposition_N640"]["total_strict_drop_pt"],
            "regex": res["quantization_cell_decomposition_N640"]["regex_drop_pt"],
            "prefix_gap": res["quantization_cell_decomposition_N640"]["prefix_gap_expansion_pt"],
            "ratio": res["quantization_cell_decomposition_N640"]["prefix_ratio_cell"],
        },
        "files_generated": res["files_generated"],
    }, indent=2))


if __name__ == "__main__":
    main()
