"""Build Cycle 1B-B Human Pilot Prep Package (Public Items, Separate Answer Key, Offline HTML App).

Extracts a balanced 12-item (+ 1 practice) human pilot set directly from the frozen
Cycle 1B-A2 paired dataset (seed 201), separates ground-truth answers into a separate
key file, and generates a 100% offline single-file HTML evaluation app with countdown
timers, Latin-square counterbalancing, informed consent gate, and local JSON download.

Invariant: AST assert == 0, CPU-only, zero external URLs/network calls in generated HTML.
"""

from __future__ import annotations

from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
COMPACT_GZ_PATH = REPO_ROOT / "experiments" / "cycle_1b" / "cycle1b_a2_prompts_compact.json.gz"
OUT_DIR = REPO_ROOT / "experiments" / "cycle_1b_b"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_offline_html(public_payload: dict[str, Any]) -> str:
    embedded_json = json.dumps(public_payload, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Cycle 1B-B Human Pilot (Offline)</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; max-width: 860px; margin: 24px auto; padding: 0 16px; line-height: 1.6; color: #1f2937; background: #f8fafc; }}
  .card {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 20px 24px; margin-bottom: 18px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }}
  h1, h2 {{ margin-top: 0; color: #0f172a; }}
  .badge {{ display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 0.85rem; font-weight: 600; background: #e0f2fe; color: #0369a1; margin-right: 8px; }}
  .timer {{ font-size: 1.4rem; font-weight: 700; color: #b91c1c; }}
  .mono {{ font-family: Consolas, Menlo, monospace; background: #f1f5f9; padding: 2px 6px; border-radius: 4px; }}
  .ex-grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 8px; margin: 12px 0; }}
  .ex-item {{ background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 6px; padding: 6px 10px; font-family: Consolas, Menlo, monospace; font-size: 0.9rem; }}
  .query-box {{ font-family: Consolas, Menlo, monospace; font-size: 1.25rem; font-weight: 700; background: #fef9c3; border: 2px solid #eab308; border-radius: 8px; padding: 12px 16px; margin: 12px 0; }}
  .btn {{ background: #2563eb; color: #fff; border: none; border-radius: 6px; padding: 10px 18px; font-size: 1rem; font-weight: 600; cursor: pointer; }}
  .btn:disabled {{ background: #94a3b8; cursor: not-allowed; }}
  .btn-sec {{ background: #475569; color: #fff; border: none; border-radius: 6px; padding: 8px 14px; font-size: 0.95rem; cursor: pointer; }}
  .choice-row {{ display: flex; gap: 10px; align-items: center; margin: 10px 0; flex-wrap: wrap; }}
  .choice-btn {{ border: 2px solid #cbd5e1; background: #fff; border-radius: 6px; padding: 8px 16px; font-size: 1rem; font-weight: 600; cursor: pointer; }}
  .choice-btn.selected {{ border-color: #2563eb; background: #dbeafe; color: #1d4ed8; }}
  .hidden {{ display: none; }}
  .rule-box {{ background: #ecfdf5; border: 1px solid #10b981; border-radius: 8px; padding: 12px 16px; margin: 12px 0; font-size: 0.95rem; }}
</style>
</head>
<body>
<div class="card" id="screen-setup">
  <h1>Cycle 1B-B 人間評価パイロット（完全オフライン）</h1>
  <p>外部サーバーへのデータ送信は一切ありません。個人名やメールアドレスは入力しないでください。</p>
  <div style="margin: 12px 0;">
    <label><strong>匿名参加者 ID（例: P001）:</strong>
      <input type="text" id="participant-id" placeholder="P001" style="padding:6px 10px; font-size:1rem; margin-left:8px;">
    </label>
  </div>
  <div style="margin: 12px 0;">
    <label><strong>割当順序（ラテン方格）:</strong>
      <select id="order-select" style="padding:6px 10px; font-size:1rem; margin-left:8px;">
        <option value="ORDER-A">ORDER-A (B1 -&gt; B2 -&gt; B3 -&gt; B4)</option>
        <option value="ORDER-B">ORDER-B (B2 -&gt; B3 -&gt; B4 -&gt; B1)</option>
        <option value="ORDER-C">ORDER-C (B3 -&gt; B4 -&gt; B1 -&gt; B2)</option>
        <option value="ORDER-D">ORDER-D (B4 -&gt; B1 -&gt; B2 -&gt; B3)</option>
      </select>
    </label>
  </div>
  <div style="margin: 16px 0; padding: 12px; background: #f1f5f9; border-radius: 6px;">
    <label style="cursor:pointer;">
      <input type="checkbox" id="consent-check">
      説明書（informed_consent_ja.md）の内容・匿名化・任意辞退の自由を理解し、自発的に参加することに同意します。
    </label>
  </div>
  <button class="btn" id="btn-start" disabled>練習問題へ進む</button>
</div>

<div class="card hidden" id="screen-task">
  <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
    <div>
      <span class="badge" id="lbl-progress">1 / 13</span>
      <span class="badge" id="lbl-block">PRACTICE</span>
    </div>
    <div class="timer">残り時間: <span id="lbl-timer">30</span> 秒</div>
  </div>
  <div id="rule-container" class="rule-box hidden"></div>
  <div id="ex-container"></div>
  <div class="query-box">出題入力: <span id="lbl-query"></span></div>
  <div class="choice-row">
    <strong>A の値:</strong>
    <button type="button" class="choice-btn" data-axis="A" data-val="0">A=0</button>
    <button type="button" class="choice-btn" data-axis="A" data-val="1">A=1</button>
    <button type="button" class="choice-btn" data-axis="A" data-val="2">A=2</button>
    <button type="button" class="choice-btn" data-axis="A" data-val="3">A=3</button>
  </div>
  <div class="choice-row">
    <strong>B の値:</strong>
    <button type="button" class="choice-btn" data-axis="B" data-val="0">B=0</button>
    <button type="button" class="choice-btn" data-axis="B" data-val="1">B=1</button>
    <button type="button" class="choice-btn" data-axis="B" data-val="2">B=2</button>
    <button type="button" class="choice-btn" data-axis="B" data-val="3">B=3</button>
  </div>
  <div style="margin-top: 16px;">
    <button class="btn" id="btn-submit" disabled>回答を確定して次へ</button>
  </div>
</div>

<div class="card hidden" id="screen-done">
  <h2>完了しました（ご協力ありがとうございました）</h2>
  <p>下のボタンを押して匿名結果 JSON ファイルをローカルに保存してください。</p>
  <button class="btn" id="btn-download">匿名結果 JSON をダウンロード</button>
  <pre id="preview-json" style="background:#f1f5f9; padding:12px; border-radius:6px; overflow:auto; max-height:260px; margin-top:14px; font-size:0.85rem;"></pre>
</div>

<script>
const PILOT_DATA = {embedded_json};
const ORDERS = {{
  "ORDER-A": ["B1", "B2", "B3", "B4"],
  "ORDER-B": ["B2", "B3", "B4", "B1"],
  "ORDER-C": ["B3", "B4", "B1", "B2"],
  "ORDER-D": ["B4", "B1", "B2", "B3"]
}};

let participantId = "";
let orderId = "ORDER-A";
let queue = [];
let curIdx = 0;
let selA = null;
let selB = null;
let timerHandle = null;
let remainingSec = 0;
let itemStartMs = 0;
let responses = [];

const pidInput = document.getElementById("participant-id");
const consentBox = document.getElementById("consent-check");
const btnStart = document.getElementById("btn-start");

function updateStartEnabled() {{
  btnStart.disabled = !(pidInput.value.trim().length > 0 && consentBox.checked);
}}
pidInput.addEventListener("input", updateStartEnabled);
consentBox.addEventListener("change", updateStartEnabled);

btnStart.addEventListener("click", () => {{
  participantId = pidInput.value.trim();
  orderId = document.getElementById("order-select").value;
  queue = [PILOT_DATA.practice_item];
  for (const bid of ORDERS[orderId]) {{
    const blk = PILOT_DATA.blocks[bid];
    for (const it of blk.items) {{
      queue.push({{ ...it, block_id: bid, time_budget_sec: blk.time_budget_sec, exemplars: blk.exemplars, disclosed_rule: blk.disclosed_rule }});
    }}
  }}
  document.getElementById("screen-setup").classList.add("hidden");
  document.getElementById("screen-task").classList.remove("hidden");
  curIdx = 0;
  responses = [];
  renderItem();
}});

document.querySelectorAll(".choice-btn").forEach(btn => {{
  btn.addEventListener("click", () => {{
    const axis = btn.getAttribute("data-axis");
    const val = parseInt(btn.getAttribute("data-val"), 10);
    if (axis === "A") selA = val;
    if (axis === "B") selB = val;
    document.querySelectorAll(`.choice-btn[data-axis="${{axis}}"]`).forEach(b => b.classList.remove("selected"));
    btn.classList.add("selected");
    document.getElementById("btn-submit").disabled = (selA === null || selB === null);
  }});
}});

function renderItem() {{
  if (timerHandle) clearInterval(timerHandle);
  selA = null; selB = null;
  document.querySelectorAll(".choice-btn").forEach(b => b.classList.remove("selected"));
  document.getElementById("btn-submit").disabled = true;

  const item = queue[curIdx];
  document.getElementById("lbl-progress").textContent = `${{curIdx + 1}} / ${{queue.length}}`;
  document.getElementById("lbl-block").textContent = `${{item.block_id}} (${{item.time_budget_sec}}s)`;
  document.getElementById("lbl-query").textContent = item.input;

  const ruleDiv = document.getElementById("rule-container");
  if (item.disclosed_rule) {{
    ruleDiv.textContent = item.disclosed_rule;
    ruleDiv.classList.remove("hidden");
  }} else {{
    ruleDiv.classList.add("hidden");
  }}

  const exDiv = document.getElementById("ex-container");
  if (item.exemplars && item.exemplars.length > 0) {{
    let html = "<div><strong>例示（Input -&gt; Output）:</strong></div><div class='ex-grid'>";
    for (const ex of item.exemplars) {{
      html += `<div class="ex-item">${{ex.input}} -&gt; <strong>${{ex.output}}</strong></div>`;
    }}
    html += "</div>";
    exDiv.innerHTML = html;
  }} else {{
    exDiv.innerHTML = "";
  }}

  remainingSec = item.time_budget_sec;
  document.getElementById("lbl-timer").textContent = String(remainingSec);
  itemStartMs = Date.now();
  timerHandle = setInterval(() => {{
    remainingSec -= 1;
    document.getElementById("lbl-timer").textContent = String(Math.max(0, remainingSec));
    if (remainingSec <= 0) {{
      clearInterval(timerHandle);
      recordAndAdvance(true);
    }}
  }}, 1000);
}}

function recordAndAdvance(timedOut) {{
  if (timerHandle) clearInterval(timerHandle);
  const item = queue[curIdx];
  const rtSec = (Date.now() - itemStartMs) / 1000.0;
  responses.push({{
    item_id: item.item_id,
    block_id: item.block_id,
    is_practice: !!item.is_practice,
    time_budget_sec: item.time_budget_sec,
    response_a: selA,
    response_b: selB,
    timed_out: timedOut,
    rt_sec: Number(rtSec.toFixed(3))
  }});
  curIdx += 1;
  if (curIdx >= queue.length) {{
    finishSession();
  }} else {{
    renderItem();
  }}
}}

document.getElementById("btn-submit").addEventListener("click", () => recordAndAdvance(false));

function finishSession() {{
  document.getElementById("screen-task").classList.add("hidden");
  document.getElementById("screen-done").classList.remove("hidden");
  const result = {{
    schema_version: "1.0",
    cycle: "Cycle 1B-B Human Pilot",
    participant_id: participantId,
    order_id: orderId,
    consent_confirmed: true,
    completed_utc: new Date().toISOString(),
    public_items_sha256: PILOT_DATA.public_items_sha256,
    responses: responses
  }};
  const txt = JSON.stringify(result, null, 2);
  document.getElementById("preview-json").textContent = txt;
  document.getElementById("btn-download").addEventListener("click", () => {{
    const blob = new Blob([txt], {{ type: "application/json" }});
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `human_pilot_${{participantId}}_${{orderId}}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }});
}}
</script>
</body>
</html>
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with gzip.open(COMPACT_GZ_PATH, "rt", encoding="utf-8") as f:
        compact = json.load(f)

    # Extract seed 201, K=16 blocks for COND-1 (REP-1xPAIR) and COND-4 (REP-3xPAIR)
    blk_c1 = None
    blk_c4 = None
    for blk in compact["blocks"]:
        if blk["seed"] == 201 and blk["K"] == 16:
            if blk["condition_id"] == "COND-1":
                blk_c1 = blk
            elif blk["condition_id"] == "COND-4":
                blk_c4 = blk
    if blk_c1 is None or blk_c4 is None:
        raise RuntimeError("Missing seed 201 K=16 COND-1/COND-4 blocks")

    c1_b = [it for it in blk_c1["items"] if it["task"] == "Task_B_seen"]
    c1_c = [it for it in blk_c1["items"] if it["task"] == "Task_C"]
    c4_b = [it for it in blk_c4["items"] if it["task"] == "Task_B_seen"]
    c4_c = [it for it in blk_c4["items"] if it["task"] == "Task_C"]

    answer_key_items: dict[str, Any] = {}

    def strip_item(item_id: str, raw_it: dict[str, Any], cond_id: str, is_practice: bool = False) -> dict[str, Any]:
        answer_key_items[item_id] = {
            "condition_id": cond_id,
            "task": raw_it["task"],
            "a": raw_it["a"],
            "b": raw_it["b"],
            "target": raw_it["target"],
            "latent_id": raw_it["latent_id"],
            "is_practice": is_practice,
        }
        return {
            "item_id": item_id,
            "input": raw_it["input"],
            "is_practice": is_practice,
        }

    # Practice item (1 item from COND-1 exemplars)
    prac_ex = blk_c1["exemplars"][0]
    practice_item = {
        "item_id": "PRAC-01",
        "block_id": "PRACTICE",
        "time_budget_sec": 60,
        "is_practice": True,
        "input": prac_ex["input"],
        "exemplars": blk_c1["exemplars"][:4],
        "disclosed_rule": "練習問題: 上の例示と同じ入力が含まれています。対応する A と B を選択してください。",
    }

    blocks_public = {
        "B1": {
            "condition_id": "COND-1",
            "time_budget_sec": 30,
            "disclosed_rule": None,
            "exemplars": [{"input": e["input"], "output": e["output"]} for e in blk_c1["exemplars"]],
            "items": [
                strip_item("B1-01", c1_b[0], "COND-1"),
                strip_item("B1-02", c1_b[1], "COND-1"),
                strip_item("B1-03", c1_c[0], "COND-1"),
                strip_item("B1-04", c1_c[1], "COND-1"),
            ],
        },
        "B2": {
            "condition_id": "COND-4",
            "time_budget_sec": 30,
            "disclosed_rule": None,
            "exemplars": [{"input": e["input"], "output": e["output"]} for e in blk_c4["exemplars"]],
            "items": [
                strip_item("B2-01", c4_b[0], "COND-4"),
                strip_item("B2-02", c4_b[1], "COND-4"),
                strip_item("B2-03", c4_c[0], "COND-4"),
                strip_item("B2-04", c4_c[1], "COND-4"),
            ],
        },
        "B3": {
            "condition_id": "COND-1",
            "time_budget_sec": 120,
            "disclosed_rule": None,
            "exemplars": [{"input": e["input"], "output": e["output"]} for e in blk_c1["exemplars"]],
            "items": [
                strip_item("B3-01", c1_c[2], "COND-1"),
                strip_item("B3-02", c1_c[3], "COND-1"),
            ],
        },
        "B4": {
            "condition_id": "COND-4",
            "time_budget_sec": 120,
            "disclosed_rule": (
                "【規則開示条件 OUT-ORACLE】入力 'S0:x0x1p0 S1:x2x3p1 V:..' から 4 ビット (x0,x1,x2,x3) を取り出し、"
                "GF(2) 逆変換 u0=(x0+x2+x3) mod 2, u1=(x0+x1+x3) mod 2, u2=(x1+x2+x3) mod 2, u3=(x0+x1+x2) mod 2 を計算し、"
                "A = u0 + 2*u1, B = u2 + 2*u3 として出力してください。"
            ),
            "exemplars": [],
            "items": [
                strip_item("B4-01", c4_c[2], "COND-4"),
                strip_item("B4-02", c4_c[3], "COND-4"),
            ],
        },
    }

    public_payload: dict[str, Any] = {
        "schema_version": "1.0",
        "project": "llm-covert-boundary",
        "cycle": "Cycle 1B-B Human Pilot",
        "source_seed": 201,
        "practice_item": practice_item,
        "blocks": blocks_public,
    }
    pub_bytes_no_hash = json.dumps(public_payload, indent=2, ensure_ascii=False).encode("utf-8")
    pub_sha = sha256_bytes(pub_bytes_no_hash)
    public_payload["public_items_sha256"] = pub_sha

    pub_path = OUT_DIR / "human_pilot_items_public.json"
    pub_path.write_text(json.dumps(public_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    key_payload = {
        "schema_version": "1.0",
        "project": "llm-covert-boundary",
        "cycle": "Cycle 1B-B Human Pilot Answer Key (SEPARATE FROM PUBLIC ITEMS)",
        "public_items_sha256": pub_sha,
        "scored_item_count": len(answer_key_items),
        "answers": answer_key_items,
    }
    key_path = OUT_DIR / "human_pilot_answer_key.json"
    key_path.write_text(json.dumps(key_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    html_text = build_offline_html(public_payload)
    html_path = OUT_DIR / "human_pilot_app.html"
    html_path.write_text(html_text, encoding="utf-8")

    # Self-verify generated HTML: offline-only (zero http/https/fetch) and zero answer key leakage
    for forbidden in ("http://", "https://", "fetch(", "XMLHttpRequest", '"answers"'):
        if forbidden in html_text:
            raise RuntimeError(f"Offline/leakage check failed: found {forbidden!r} in human_pilot_app.html")

    print(
        f"[Cycle 1B-B Prep] Generated public items ({len(answer_key_items)} scored + 1 practice), "
        f"separate answer key, and offline HTML ({len(html_text)} bytes, 0 external calls) | "
        f"public_sha256={pub_sha[:16]}..."
    )


if __name__ == "__main__":
    main()
