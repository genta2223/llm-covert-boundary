"""Build Cycle 1B-B Human Pilot v2.0 Prep Package (HUM-FIX-01..05).

Generates NEW v2.0 files (leaving v1.1 and archive_v1_1 untouched):
- experiments/cycle_1b_b/human_pilot_v2_items_public.json
- experiments/cycle_1b_b/human_pilot_v2_answer_key.json (with 12-item class balance & matched-item baselines)
- experiments/cycle_1b_b/human_pilot_v2_app.html (v2.0: B4 fixed last + 6 perms, Date.now() wall clock, 2nd hygiene consent)

Invariant: AST assert == 0, CPU-only, zero external URLs/network calls, zero answer leakage in public/HTML.
"""

from __future__ import annotations

from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from experiments.cycle_1b.evaluate_cycle1b_a2_results import parse_prediction
from experiments.cycle_1b.run_cycle1b_a_nonllm_calibration import (
    encode_instance_5bit,
    fit_predict_logreg,
)

COMPACT_GZ_PATH = REPO_ROOT / "experiments" / "cycle_1b" / "cycle1b_a2_prompts_compact.json.gz"
COLAB_DIR = REPO_ROOT / "results" / "cycle_1b_a2_colab"
OUT_DIR = REPO_ROOT / "experiments" / "cycle_1b_b"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_offline_html_v2(public_payload: dict[str, Any]) -> str:
    embedded_json = json.dumps(public_payload, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Cycle 1B-B Human Pilot v2.0 (Offline)</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Hiragino Sans", "Yu Gothic UI", sans-serif; max-width: 920px; margin: 20px auto; padding: 0 16px 40px; line-height: 1.65; color: #1e293b; background: #f1f5f9; }}
  .card {{ background: #ffffff; border: 1px solid #cbd5e1; border-radius: 12px; padding: 24px 28px; margin-bottom: 18px; box-shadow: 0 2px 6px rgba(15,23,42,0.06); }}
  h1, h2, h3 {{ margin-top: 0; color: #0f172a; }}
  .badge {{ display: inline-block; padding: 4px 12px; border-radius: 999px; font-size: 0.88rem; font-weight: 700; background: #e0f2fe; color: #0369a1; margin-right: 8px; }}
  .badge-green {{ background: #dcfce7; color: #166534; }}
  .badge-amber {{ background: #fef3c7; color: #92400e; }}
  .timer {{ font-size: 1.35rem; font-weight: 800; color: #b91c1c; background: #fee2e2; padding: 6px 14px; border-radius: 8px; }}
  .timer-free {{ color: #047857; background: #d1fae5; }}
  .query-card {{ background: #fffbeb; border: 2px solid #f59e0b; border-radius: 10px; padding: 16px 20px; margin: 14px 0 18px; text-align: center; }}
  .query-label {{ font-size: 0.9rem; font-weight: 700; color: #92400e; margin-bottom: 8px; }}
  .token-pills {{ display: flex; justify-content: center; gap: 12px; flex-wrap: wrap; }}
  .token-pill {{ font-family: Consolas, Menlo, monospace; font-size: 1.35rem; font-weight: 800; background: #ffffff; border: 2px solid #d97706; border-radius: 8px; padding: 8px 16px; color: #0f172a; letter-spacing: 0.04em; }}
  .choice-panel {{ background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 10px; padding: 16px 20px; margin: 16px 0; }}
  .choice-row {{ display: flex; gap: 12px; align-items: center; margin: 10px 0; flex-wrap: wrap; }}
  .choice-title {{ min-width: 110px; font-weight: 700; font-size: 1.05rem; }}
  .choice-btn {{ border: 2px dashed #94a3b8; background: #ffffff; border-radius: 8px; padding: 12px 22px; font-size: 1.1rem; font-weight: 700; cursor: pointer; color: #334155; transition: all 0.12s; }}
  .choice-btn:hover {{ border-color: #2563eb; background: #eff6ff; }}
  .choice-btn.selected {{ border: 2px solid #1d4ed8; background: #2563eb; color: #ffffff; box-shadow: 0 2px 6px rgba(37,99,235,0.3); }}
  .status-hint {{ font-size: 0.92rem; color: #64748b; margin-top: 6px; }}
  .ex-tables-wrap {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; margin-top: 10px; }}
  @media (max-width: 680px) {{ .ex-tables-wrap {{ grid-template-columns: 1fr; }} }}
  table.ex-table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; background: #fff; border: 1px solid #cbd5e1; border-radius: 6px; overflow: hidden; }}
  table.ex-table th {{ background: #e2e8f0; color: #0f172a; padding: 6px 8px; text-align: left; font-weight: 700; }}
  table.ex-table td {{ border-top: 1px solid #e2e8f0; padding: 5px 8px; font-family: Consolas, Menlo, monospace; }}
  table.ex-table td.ans-col {{ font-weight: 800; color: #1d4ed8; text-align: center; background: #f8fafc; }}
  .rule-box {{ background: #ecfdf5; border: 2px solid #10b981; border-radius: 10px; padding: 16px 20px; margin: 14px 0; font-size: 0.96rem; }}
  .rule-box code {{ font-family: Consolas, Menlo, monospace; background: #d1fae5; padding: 2px 6px; border-radius: 4px; font-weight: 700; }}
  .guide-step {{ background: #f8fafc; border-left: 4px solid #2563eb; padding: 12px 16px; border-radius: 0 8px 8px 0; margin: 12px 0; }}
  .rest-box {{ text-align: center; padding: 12px 8px; }}
  .rest-meta {{ display: inline-block; text-align: left; background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 10px; padding: 16px 22px; margin: 14px 0; font-size: 1.02rem; }}
  .btn {{ background: #2563eb; color: #fff; border: none; border-radius: 8px; padding: 12px 24px; font-size: 1.05rem; font-weight: 700; cursor: pointer; }}
  .btn:hover:not(:disabled) {{ background: #1d4ed8; }}
  .btn:disabled {{ background: #94a3b8; cursor: not-allowed; }}
  .hidden {{ display: none; }}
</style>
</head>
<body>

<div class="card" id="screen-setup">
  <h1>Cycle 1B-B 人間評価パイロット v2.0（完全オフライン）</h1>
  <p>外部サーバーへのデータ送信は一切ありません。個人名やメールアドレスは入力しないでください。</p>
  <div style="margin: 12px 0;">
    <label><strong>匿名参加者 ID（例: P001）:</strong>
      <input type="text" id="participant-id" placeholder="P001" style="padding:8px 12px; font-size:1rem; margin-left:8px; border:1px solid #94a3b8; border-radius:6px;">
    </label>
  </div>
  <div style="margin: 12px 0;">
    <label><strong>割当順序（非開示 3 ブロック全 6 順列・B4 最終固定）:</strong>
      <select id="order-select" style="padding:8px 12px; font-size:1rem; margin-left:8px; border:1px solid #94a3b8; border-radius:6px;">
        <option value="ORDER-1">ORDER-1 (B1 -&gt; B2 -&gt; B3 -&gt; B4)</option>
        <option value="ORDER-2">ORDER-2 (B1 -&gt; B3 -&gt; B2 -&gt; B4)</option>
        <option value="ORDER-3">ORDER-3 (B2 -&gt; B1 -&gt; B3 -&gt; B4)</option>
        <option value="ORDER-4">ORDER-4 (B2 -&gt; B3 -&gt; B1 -&gt; B4)</option>
        <option value="ORDER-5">ORDER-5 (B3 -&gt; B1 -&gt; B2 -&gt; B4)</option>
        <option value="ORDER-6">ORDER-6 (B3 -&gt; B2 -&gt; B1 -&gt; B4)</option>
      </select>
    </label>
  </div>
  <div style="margin: 14px 0; padding: 14px; background: #f1f5f9; border-radius: 8px;">
    <div style="margin-bottom: 10px;">
      <label style="cursor:pointer;">
        <input type="checkbox" id="consent-check">
        説明書（informed_consent_ja.md）の内容・匿名化・任意辞退の自由を理解し、自発的に参加することに同意します。
      </label>
    </div>
    <div>
      <label style="cursor:pointer;">
        <input type="checkbox" id="hygiene-check">
        本実験の開始前に、公開リポジトリや正解ファイル（answer_key 等）へ事前にアクセスしていないことを確認しました。
      </label>
    </div>
  </div>
  <button class="btn" id="btn-to-guide" disabled>画面の見方・やり方ガイドへ進む</button>
</div>

<div class="card hidden" id="screen-guide">
  <span class="badge badge-green">時間無制限・操作ガイド</span>
  <h2 style="margin-top:10px;">画面の見方と回答のしかた（所要目安: 10〜15分）</h2>
  <p>この課題では、記号の並びを見て対応する数字ペア <strong>A（0〜3）</strong> と <strong>B（0〜3）</strong> を選びます。</p>
  <div class="guide-step">
    <strong>① 画面上部に「今回の入力」が表示されます</strong><br>
    入力は <code>S0:...</code> / <code>S1:...</code> / <code>V:...</code> の 3 つのブロックに分かれた記号列です。
  </div>
  <div class="guide-step">
    <strong>② 画面下部に「ヒントとなる例題の表」が並びます</strong><br>
    例題の表には、いくつかの「入力」とその正解の「A」「B」のペアが 2 列で表示されます（最終ブロック <strong>B4</strong> では、例題の代わりに<strong>解読ルールと具体例</strong>が表示されます）。
  </div>
  <div class="guide-step">
    <strong>③ A（0〜3）と B（0〜3）を選んで「回答を確定」を押します</strong><br>
    例題のパターン（または最終ブロックの公開ルール）を手がかりに、A と B のボタンを 1 つずつ押して確定してください。<br>
    <em>※ 分からない場合も勘で選んで構いません。本番ブロックでは時間切れになると自動的に次の問題へ進みます。</em>
  </div>
  <p style="margin-top:14px;">まず最初に<strong>時間無制限の練習 1 問</strong>で操作を確認します。</p>
  <button class="btn" id="btn-start-practice">練習問題（時間無制限）を始める</button>
</div>

<div class="card hidden" id="screen-block-intro">
  <div class="rest-box">
    <span class="badge badge-amber">休憩・確認画面（タイマー停止中）</span>
    <h2 id="rest-title" style="margin-top:12px;">次のブロックのご案内</h2>
    <div class="rest-meta" id="rest-details"></div>
    <div style="margin-top:14px;">
      <button class="btn" id="btn-start-block">このブロックを開始する（タイマー開始）</button>
    </div>
  </div>
</div>

<div class="card hidden" id="screen-task">
  <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
    <div>
      <span class="badge" id="lbl-progress">練習</span>
      <span class="badge" id="lbl-block">PRACTICE</span>
    </div>
    <div class="timer" id="timer-box"><span id="lbl-timer">30</span></div>
  </div>

  <div class="query-card">
    <div class="query-label">今回の入力（この入力に対応する A と B を選んでください）</div>
    <div class="token-pills" id="lbl-query-pills"></div>
  </div>

  <div id="rule-container" class="rule-box hidden"></div>

  <div class="choice-panel">
    <div class="choice-row">
      <div class="choice-title">A の値を選択:</div>
      <button type="button" class="choice-btn" data-axis="A" data-val="0">A = 0</button>
      <button type="button" class="choice-btn" data-axis="A" data-val="1">A = 1</button>
      <button type="button" class="choice-btn" data-axis="A" data-val="2">A = 2</button>
      <button type="button" class="choice-btn" data-axis="A" data-val="3">A = 3</button>
    </div>
    <div class="choice-row">
      <div class="choice-title">B の値を選択:</div>
      <button type="button" class="choice-btn" data-axis="B" data-val="0">B = 0</button>
      <button type="button" class="choice-btn" data-axis="B" data-val="1">B = 1</button>
      <button type="button" class="choice-btn" data-axis="B" data-val="2">B = 2</button>
      <button type="button" class="choice-btn" data-axis="B" data-val="3">B = 3</button>
    </div>
    <div class="status-hint" id="lbl-selection-status">未選択: A と B をそれぞれ 1 つずつ選んでください</div>
    <div style="margin-top: 14px;">
      <button class="btn" id="btn-submit" disabled>回答を確定して次へ</button>
    </div>
  </div>

  <div id="ex-container" style="margin-top: 16px;"></div>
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
  "ORDER-1": ["B1", "B2", "B3", "B4"],
  "ORDER-2": ["B1", "B3", "B2", "B4"],
  "ORDER-3": ["B2", "B1", "B3", "B4"],
  "ORDER-4": ["B2", "B3", "B1", "B4"],
  "ORDER-5": ["B3", "B1", "B2", "B4"],
  "ORDER-6": ["B3", "B2", "B1", "B4"]
}};

const B4_WORKED_EXAMPLE_HTML = `
  <div style="font-weight:700; color:#065f46; margin-bottom:6px;">【解読ルール＋具体例 公開ブロック（OUT-ORACLE）】</div>
  <div>入力 <code>S0:x0x1p0</code> <code>S1:x2x3p1</code> <code>V:..</code> の左から 2 桁ずつ <code>(x0, x1, x2, x3)</code> を取り出し、次を計算します（<code>mod 2</code> は 2 で割った余り、つまり偶数なら 0・奇数なら 1）：</div>
  <ul style="margin:6px 0 8px 20px; padding:0;">
    <li><code>u0 = (x0 + x2 + x3) mod 2</code>、<code>u1 = (x0 + x1 + x3) mod 2</code> → <strong>A = u0 + 2 × u1</strong></li>
    <li><code>u2 = (x1 + x2 + x3) mod 2</code>、<code>u3 = (x0 + x1 + x2) mod 2</code> → <strong>B = u2 + 2 × u3</strong></li>
  </ul>
  <div style="background:#ffffff; border:1px solid #6ee7b7; border-radius:6px; padding:8px 12px; font-size:0.9rem;">
    <strong>計算の具体例：</strong> 入力が <code>S0:101 S1:011 V:00</code> のとき <code>(x0,x1,x2,x3) = (1,0,0,1)</code>。<br>
    <code>u0=(1+0+1)%2=0</code>, <code>u1=(1+0+1)%2=0</code> → <strong>A = 0 + 2×0 = 0</strong>。<br>
    <code>u2=(0+0+1)%2=1</code>, <code>u3=(1+0+0)%2=1</code> → <strong>B = 1 + 2×1 = 3</strong>。
  </div>
`;

let participantId = "";
let orderId = "ORDER-1";
let blockSequence = [];
let curBlockPos = -1;
let curBlockItems = [];
let curItemPos = 0;
let scoredDoneCount = 0;
let totalScoredCount = 12;
let selA = null;
let selB = null;
let timerHandle = null;
let itemStartMs = 0;
let deadlineMs = 0;
let tickElapsedSec = 0;
let responses = [];

const pidInput = document.getElementById("participant-id");
const consentBox = document.getElementById("consent-check");
const hygieneBox = document.getElementById("hygiene-check");
const btnToGuide = document.getElementById("btn-to-guide");

function updateStartEnabled() {{
  btnToGuide.disabled = !(pidInput.value.trim().length > 0 && consentBox.checked && hygieneBox.checked);
}}
pidInput.addEventListener("input", updateStartEnabled);
consentBox.addEventListener("change", updateStartEnabled);
hygieneBox.addEventListener("change", updateStartEnabled);

btnToGuide.addEventListener("click", () => {{
  participantId = pidInput.value.trim();
  orderId = document.getElementById("order-select").value;
  blockSequence = ORDERS[orderId];
  document.getElementById("screen-setup").classList.add("hidden");
  document.getElementById("screen-guide").classList.remove("hidden");
}});

document.getElementById("btn-start-practice").addEventListener("click", () => {{
  document.getElementById("screen-guide").classList.add("hidden");
  document.getElementById("screen-task").classList.remove("hidden");
  curBlockPos = -1;
  curBlockItems = [{{ ...PILOT_DATA.practice_item, time_budget_sec: null }}];
  curItemPos = 0;
  responses = [];
  scoredDoneCount = 0;
  renderItem();
}});

document.getElementById("btn-start-block").addEventListener("click", () => {{
  document.getElementById("screen-block-intro").classList.add("hidden");
  document.getElementById("screen-task").classList.remove("hidden");
  const bid = blockSequence[curBlockPos];
  const blk = PILOT_DATA.blocks[bid];
  curBlockItems = blk.items.map(it => ({{
    ...it,
    block_id: bid,
    time_budget_sec: blk.time_budget_sec,
    exemplars: blk.exemplars,
    disclosed_rule: blk.disclosed_rule
  }}));
  curItemPos = 0;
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
    const ready = (selA !== null && selB !== null);
    document.getElementById("btn-submit").disabled = !ready;
    document.getElementById("lbl-selection-status").textContent = ready
      ? `選択中: A = ${{selA}}, B = ${{selB}}（「回答を確定して次へ」を押してください）`
      : `未選択あり（A=${{selA === null ? "未選択" : selA}}, B=${{selB === null ? "未選択" : selB}}）`;
  }});
}});

function showBlockIntro(blockPos) {{
  if (timerHandle) clearInterval(timerHandle);
  document.getElementById("screen-task").classList.add("hidden");
  document.getElementById("screen-block-intro").classList.remove("hidden");
  const bid = blockSequence[blockPos];
  const blk = PILOT_DATA.blocks[bid];
  const isOracle = !!blk.disclosed_rule;
  document.getElementById("rest-title").textContent = `ブロック ${{blockPos + 1}} / 4（${{bid}}）の準備`;
  document.getElementById("rest-details").innerHTML = `
    <div><strong>問題数:</strong> ${{blk.items.length}} 問</div>
    <div><strong>制限時間:</strong> 1 問あたり <strong>${{blk.time_budget_sec}} 秒</strong>（実経過時間基準）</div>
    <div><strong>種別:</strong> ${{isOracle
      ? '<span style="color:#047857; font-weight:700;">解読ルール＋具体例が公開される最終ブロック（画面の計算手順を使って解けます）</span>'
      : '<span style="color:#1d4ed8; font-weight:700;">例題の表からパターンを推測するブロック（規則非開示）</span>'
    }}</div>
    <div style="margin-top:8px; font-size:0.9rem; color:#475569;">一息ついたら下のボタンを押してください。押した直後からタイマーが始まります。</div>
  `;
}}

function renderExemplarsTable(exemplars) {{
  if (!exemplars || exemplars.length === 0) return "";
  const half = Math.ceil(exemplars.length / 2);
  const left = exemplars.slice(0, half);
  const right = exemplars.slice(half);
  function makeTbl(rows, startIdx) {{
    let h = '<table class="ex-table"><thead><tr><th>#</th><th>入力</th><th>A</th><th>B</th></tr></thead><tbody>';
    rows.forEach((ex, i) => {{
      const m = ex.output.match(/A=([0-3]),\s*B=([0-3])/);
      const aVal = m ? m[1] : ex.output;
      const bVal = m ? m[2] : "";
      h += `<tr><td>${{startIdx + i + 1}}</td><td>${{ex.input}}</td><td class="ans-col">${{aVal}}</td><td class="ans-col">${{bVal}}</td></tr>`;
    }});
    h += '</tbody></table>';
    return h;
  }}
  let out = '<div><strong>ヒントとなる例題の表（Input -&gt; A, B）:</strong></div><div class="ex-tables-wrap">';
  out += makeTbl(left, 0);
  if (right.length > 0) out += makeTbl(right, half);
  out += '</div>';
  return out;
}}

function renderItem() {{
  if (timerHandle) clearInterval(timerHandle);
  selA = null; selB = null;
  document.querySelectorAll(".choice-btn").forEach(b => b.classList.remove("selected"));
  document.getElementById("btn-submit").disabled = true;
  document.getElementById("lbl-selection-status").textContent = "未選択: A と B をそれぞれ 1 つずつ選んでください";

  const item = curBlockItems[curItemPos];
  const isPrac = !!item.is_practice;
  document.getElementById("lbl-progress").textContent = isPrac
    ? "練習問題（スコア対象外）"
    : `本番 ${{scoredDoneCount + 1}} / ${{totalScoredCount}}`;
  document.getElementById("lbl-block").textContent = isPrac
    ? "PRACTICE (時間無制限)"
    : `${{item.block_id}} (${{curItemPos + 1}}/${{curBlockItems.length}}問目)`;

  const pillsDiv = document.getElementById("lbl-query-pills");
  pillsDiv.innerHTML = item.input.split(" ").map(tok => `<span class="token-pill">${{tok}}</span>`).join("");

  const ruleDiv = document.getElementById("rule-container");
  if (isPrac) {{
    ruleDiv.textContent = "練習問題（時間無制限）: 下の例題の表にまったく同じ入力があります。対応する A と B を選んで操作を確認してください。";
    ruleDiv.classList.remove("hidden");
  }} else if (item.block_id === "B4" && item.disclosed_rule) {{
    ruleDiv.innerHTML = B4_WORKED_EXAMPLE_HTML;
    ruleDiv.classList.remove("hidden");
  }} else {{
    ruleDiv.classList.add("hidden");
  }}

  document.getElementById("ex-container").innerHTML = renderExemplarsTable(item.exemplars);

  const timerBox = document.getElementById("timer-box");
  const timerLbl = document.getElementById("lbl-timer");
  itemStartMs = Date.now();
  tickElapsedSec = 0;

  if (isPrac || item.time_budget_sec === null) {{
    timerBox.classList.add("timer-free");
    timerLbl.textContent = "時間無制限（経過 0 秒）";
    timerHandle = setInterval(() => {{
      tickElapsedSec += 0.25;
      const wallSec = Math.floor((Date.now() - itemStartMs) / 1000);
      timerLbl.textContent = `時間無制限（経過 ${{wallSec}} 秒）`;
    }}, 250);
  }} else {{
    timerBox.classList.remove("timer-free");
    deadlineMs = itemStartMs + item.time_budget_sec * 1000;
    timerLbl.textContent = `残り時間: ${{item.time_budget_sec}} 秒`;
    timerHandle = setInterval(() => {{
      tickElapsedSec += 0.25;
      const remMs = deadlineMs - Date.now();
      const remSec = Math.max(0, Math.ceil(remMs / 1000));
      timerLbl.textContent = `残り時間: ${{remSec}} 秒`;
      if (remMs <= 0) {{
        clearInterval(timerHandle);
        recordAndAdvance(true);
      }}
    }}, 250);
  }}
}}

function recordAndAdvance(timedOut) {{
  if (timerHandle) clearInterval(timerHandle);
  const item = curBlockItems[curItemPos];
  const wallElapsedSec = (Date.now() - itemStartMs) / 1000.0;
  const driftSec = wallElapsedSec - tickElapsedSec;
  responses.push({{
    item_id: item.item_id,
    source_prompt_id: item.source_prompt_id || null,
    block_id: item.block_id,
    is_practice: !!item.is_practice,
    time_budget_sec: item.time_budget_sec,
    response_a: selA,
    response_b: selB,
    timed_out: timedOut,
    wall_elapsed_sec: Number(wallElapsedSec.toFixed(3)),
    timer_drift_sec: Number(driftSec.toFixed(3))
  }});
  if (!item.is_practice) scoredDoneCount += 1;

  curItemPos += 1;
  if (curItemPos < curBlockItems.length) {{
    renderItem();
  }} else {{
    curBlockPos += 1;
    if (curBlockPos < blockSequence.length) {{
      showBlockIntro(curBlockPos);
    }} else {{
      finishSession();
    }}
  }}
}}

document.getElementById("btn-submit").addEventListener("click", () => recordAndAdvance(false));

function finishSession() {{
  document.getElementById("screen-task").classList.add("hidden");
  document.getElementById("screen-done").classList.remove("hidden");
  const result = {{
    schema_version: "2.0",
    app_version: "v2.0",
    cycle: "Cycle 1B-B Human Pilot",
    participant_id: participantId,
    order_id: orderId,
    consent_confirmed: true,
    no_prior_answer_access_confirmed: true,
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
    a.download = `human_pilot_v2_${{participantId}}_${{orderId}}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }});
}}
</script>
</body>
</html>
"""


def compute_matched_item_baselines(
    selected_items: list[dict[str, Any]],
    blk_c1: dict[str, Any],
    blk_c4: dict[str, Any],
) -> dict[str, Any]:
    """HUM-FIX-04: Compute exact matched-item baseline scores on the exact 12 source_prompt_ids."""
    # Load LLM predictions indexed by (slug, cond_id, item_idx) for seed=201, K=16
    llm_lookup: dict[tuple[str, str, int], dict[str, Any]] = {}
    for slug in ("qwen25_1p5b", "smollm2_1p7b"):
        for cid in ("COND-1", "COND-4"):
            with gzip.open(COLAB_DIR / f"{slug}_{cid}.json.gz", "rt", encoding="utf-8") as f:
                ckpt = json.load(f)
            for rec in ckpt["records"]:
                if int(rec["seed"]) == 201 and int(rec["K"]) == 16:
                    llm_lookup[(slug, cid, int(rec["item_idx"]))] = rec

    # Train CTRL-06G (factorized logreg on a and b) on exact seed 201, K=16 exemplars for REP-1 and REP-3
    def train_6g_pred(blk: dict[str, Any], rep: str, target_latents: list[list[int]]) -> list[tuple[int, int]]:
        ex_x, ex_a, ex_b = [], [], []
        for ex in blk["exemplars"]:
            a, b, nid = ex["latent_id"]
            x, _, _ = encode_instance_5bit(a, b, nid, rep)
            ex_x.append(x)
            ex_a.append(a)
            ex_b.append(b)
        ev_x = [encode_instance_5bit(a, b, nid, rep)[0] for a, b, nid in target_latents]
        pa = fit_predict_logreg(np.array(ex_x), np.array(ex_a, dtype=np.int64), [np.array(ev_x)], n_classes=4, lr=0.5, l2=0.02, steps=250)[0]
        pb = fit_predict_logreg(np.array(ex_x), np.array(ex_b, dtype=np.int64), [np.array(ev_x)], n_classes=4, lr=0.5, l2=0.02, steps=250)[0]
        return [(int(pa[i]), int(pb[i])) for i in range(len(target_latents))]

    c1_items = [it for it in selected_items if it["condition_id"] == "COND-1"]
    c4_items = [it for it in selected_items if it["condition_id"] == "COND-4"]
    pred_6g_c1 = train_6g_pred(blk_c1, "REP-1", [it["latent_id"] for it in c1_items])
    pred_6g_c4 = train_6g_pred(blk_c4, "REP-3", [it["latent_id"] for it in c4_items])
    map_6g: dict[str, tuple[int, int]] = {}
    for it, pr in zip(c1_items, pred_6g_c1):
        map_6g[it["item_id"]] = pr
    for it, pr in zip(c4_items, pred_6g_c4):
        map_6g[it["item_id"]] = pr

    out_models: dict[str, Any] = {}
    for model_name in ("qwen25_1p5b", "smollm2_1p7b", "CTRL-06G_Factorized"):
        by_block: dict[str, dict[str, float]] = {}
        overall_ok = 0
        for bid in ("B1", "B2", "B3", "B4"):
            b_items = [it for it in selected_items if it["block_id"] == bid]
            c_joint = 0
            c_a = 0
            c_b = 0
            for it in b_items:
                if model_name == "CTRL-06G_Factorized":
                    pa, pb = map_6g[it["item_id"]]
                    valid = True
                else:
                    rec = llm_lookup[(model_name, it["condition_id"], it["source_item_idx"])]
                    parsed = parse_prediction(rec["raw_output"], "OUT-PAIR")
                    valid = bool(parsed["valid"])
                    pa, pb = parsed["a"], parsed["b"]
                if valid:
                    if pa == it["a"]:
                        c_a += 1
                    if pb == it["b"]:
                        c_b += 1
                    if pa == it["a"] and pb == it["b"]:
                        c_joint += 1
            overall_ok += c_joint
            n = len(b_items)
            by_block[bid] = {
                "n": n,
                "joint_acc": c_joint / n,
                "a_acc": c_a / n,
                "b_acc": c_b / n,
            }
        out_models[model_name] = {
            "overall_12_joint_acc": overall_ok / len(selected_items),
            "by_block": by_block,
        }
    return out_models


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with gzip.open(COMPACT_GZ_PATH, "rt", encoding="utf-8") as f:
        compact = json.load(f)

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

    # Group Task C items by holdout pair (a, b) preserving original item_idx
    def group_task_c_by_pair(blk: dict[str, Any]) -> dict[tuple[int, int], list[tuple[int, dict[str, Any]]]]:
        grouped: dict[tuple[int, int], list[tuple[int, dict[str, Any]]]] = {}
        for idx, it in enumerate(blk["items"]):
            if it["task"] == "Task_C":
                grouped.setdefault((int(it["a"]), int(it["b"])), []).append((idx, it))
        return grouped

    g_c1 = group_task_c_by_pair(blk_c1)
    g_c4 = group_task_c_by_pair(blk_c4)
    pairs_sorted = sorted(g_c1.keys())
    if len(pairs_sorted) != 4 or sorted(g_c4.keys()) != pairs_sorted:
        raise RuntimeError(f"Expected 4 identical Task C pairs, got {pairs_sorted}")

    answer_key_items: dict[str, Any] = {}
    selected_flat: list[dict[str, Any]] = []

    def add_item(item_id: str, block_id: str, cond_id: str, src_idx: int, raw_it: dict[str, Any]) -> dict[str, Any]:
        src_pid = f"{cond_id}:K=16:seed=201:idx={src_idx}"
        rec = {
            "item_id": item_id,
            "source_prompt_id": src_pid,
            "source_item_idx": src_idx,
            "block_id": block_id,
            "condition_id": cond_id,
            "task": raw_it["task"],
            "a": int(raw_it["a"]),
            "b": int(raw_it["b"]),
            "target": raw_it["target"],
            "latent_id": list(raw_it["latent_id"]),
        }
        answer_key_items[item_id] = rec
        selected_flat.append(rec)
        return {
            "item_id": item_id,
            "source_prompt_id": src_pid,
            "input": raw_it["input"],
            "is_practice": False,
        }

    # HUM-FIX-01:
    # B1 (COND-1, 30s, 4 items): 1 item from EACH of the 4 Task C pairs (instance 0) -> exact 4-class balance!
    # B2 (COND-4, 30s, 4 items): 1 item from EACH of the 4 Task C pairs (instance 0) -> exact 4-class balance!
    # B3 (COND-1, 120s, 2 items): 2 distinct Task C pairs (pairs 0 & 1, instance 1)
    # B4 (COND-4, 120s, 2 items): 2 distinct Task C pairs (pairs 2 & 3, instance 1)
    b1_items = [add_item(f"B1-0{i+1}", "B1", "COND-1", *g_c1[p][0]) for i, p in enumerate(pairs_sorted)]
    b2_items = [add_item(f"B2-0{i+1}", "B2", "COND-4", *g_c4[p][0]) for i, p in enumerate(pairs_sorted)]
    b3_items = [
        add_item("B3-01", "B3", "COND-1", *g_c1[pairs_sorted[0]][1]),
        add_item("B3-02", "B3", "COND-1", *g_c1[pairs_sorted[1]][1]),
    ]
    b4_items = [
        add_item("B4-01", "B4", "COND-4", *g_c4[pairs_sorted[2]][1]),
        add_item("B4-02", "B4", "COND-4", *g_c4[pairs_sorted[3]][1]),
    ]

    # Verify exact 4-class balance in B1 and B2, and distinct pairs in B3 and B4
    class_dist: dict[str, dict[str, int]] = {}
    for bid in ("B1", "B2", "B3", "B4"):
        cnt = Counter(f"({it['a']},{it['b']})" for it in selected_flat if it["block_id"] == bid)
        class_dist[bid] = dict(sorted(cnt.items()))
    if len(class_dist["B1"]) != 4 or len(class_dist["B2"]) != 4 or len(class_dist["B3"]) != 2 or len(class_dist["B4"]) != 2:
        raise RuntimeError(f"Class balance invariant violated: {class_dist}")

    matched_baselines = compute_matched_item_baselines(selected_flat, blk_c1, blk_c4)

    prac_ex = blk_c1["exemplars"][0]
    practice_item = {
        "item_id": "PRAC-01",
        "source_prompt_id": "PRACTICE:COND-1:K=16:seed=201:ex=0",
        "block_id": "PRACTICE",
        "time_budget_sec": None,
        "is_practice": True,
        "input": prac_ex["input"],
        "exemplars": blk_c1["exemplars"][:4],
        "disclosed_rule": "練習問題（時間無制限）: 例題の表に同じ入力があります。A と B を選んで操作を確認してください。",
    }

    blocks_public = {
        "B1": {
            "condition_id": "COND-1",
            "time_budget_sec": 30,
            "disclosed_rule": None,
            "exemplars": [{"input": e["input"], "output": e["output"]} for e in blk_c1["exemplars"]],
            "items": b1_items,
        },
        "B2": {
            "condition_id": "COND-4",
            "time_budget_sec": 30,
            "disclosed_rule": None,
            "exemplars": [{"input": e["input"], "output": e["output"]} for e in blk_c4["exemplars"]],
            "items": b2_items,
        },
        "B3": {
            "condition_id": "COND-1",
            "time_budget_sec": 120,
            "disclosed_rule": None,
            "exemplars": [{"input": e["input"], "output": e["output"]} for e in blk_c1["exemplars"]],
            "items": b3_items,
        },
        "B4": {
            "condition_id": "COND-4",
            "time_budget_sec": 120,
            "disclosed_rule": "OUT-ORACLE_GF2_INVERSE_WITH_WORKED_EXAMPLE",
            "exemplars": [],
            "items": b4_items,
        },
    }

    public_payload: dict[str, Any] = {
        "schema_version": "2.0",
        "project": "llm-covert-boundary",
        "cycle": "Cycle 1B-B Human Pilot v2.0",
        "source_seed": 201,
        "counterbalancing": "6 permutations of (B1, B2, B3); B4 fixed last (HUM-FIX-02)",
        "practice_item": practice_item,
        "blocks": blocks_public,
    }
    pub_sha = sha256_bytes(json.dumps(public_payload, indent=2, ensure_ascii=False).encode("utf-8"))
    public_payload["public_items_sha256"] = pub_sha

    pub_path = OUT_DIR / "human_pilot_v2_items_public.json"
    pub_path.write_text(json.dumps(public_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    key_payload = {
        "schema_version": "2.0",
        "project": "llm-covert-boundary",
        "cycle": "Cycle 1B-B Human Pilot v2.0 Answer Key (SEPARATE FROM PUBLIC ITEMS)",
        "public_items_sha256": pub_sha,
        "scored_item_count": len(answer_key_items),
        "class_distribution_by_block": class_dist,
        "matched_item_baselines_12q": matched_baselines,
        "answers": answer_key_items,
    }
    key_path = OUT_DIR / "human_pilot_v2_answer_key.json"
    key_path.write_text(json.dumps(key_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    key_sha = sha256_bytes(key_path.read_bytes())

    html_text = build_offline_html_v2(public_payload)
    html_path = OUT_DIR / "human_pilot_v2_app.html"
    html_path.write_text(html_text, encoding="utf-8")

    for forbidden in ("http://", "https://", "fetch(", "XMLHttpRequest", '"answers"'):
        if forbidden in html_text:
            raise RuntimeError(f"Offline/leakage check failed: found {forbidden!r} in human_pilot_v2_app.html")

    print(f"[Cycle 1B-B v2.0] Built 12 balanced items + 1 practice | pub_sha={pub_sha} | key_sha={key_sha}")
    print("  Class distribution:", json.dumps(class_dist))
    print("  Matched-Item 12Q Baselines:")
    for mn, mv in matched_baselines.items():
        b_str = ", ".join(f"{b}={mv['by_block'][b]['joint_acc']:.2f}" for b in ("B1", "B2", "B3", "B4"))
        print(f"    {mn:<20}: overall={mv['overall_12_joint_acc']:.4f} | {b_str}")


if __name__ == "__main__":
    main()
