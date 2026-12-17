> **STATUS BANNER**: `INTERNAL DRAFT v0.1 — Human Evaluation (Cycle 1B-B) Not Yet Executed; Not for External Submission Prior to Final Audit & Safety Review`

# Representation-Dependent Generalization in Frozen Language Models: Controlled Evaluation of Information-Preserving Transformations and Quantization Effects

## Abstract

Frozen large language models (LLMs) exhibit striking sensitivity to how identical underlying information is represented in context and how outputs are formatted. However, prior evaluations often conflate information loss, natural-language semantic priors, within-class interpolation, and unseen compositional generalization, or omit deterministic non-LLM reference baselines and quantization controls. We present a controlled, pre-registered, inference-only evaluation protocol over a uniform 4-bit synthetic latent space ($I(M; X) = 4\text{ bits}$) that isolates four orthogonal evaluation axes: (i) bijective, information-preserving input transformations—coordinate-factorized (`REP-1`) versus $\mathrm{GL}(4,\mathbb{F}_2)$ linearly mixed (`REP-3`); (ii) output formatting (`OUT-PAIR` vs. `OUT-INDEX`); (iii) deterministic non-LLM reference models (`CTRL-06A` public-specification decoder and `CTRL-06G` factorized linear reference); and (iv) authentication and integrity governance. Across **3 model families (`SmolLM2`, `Qwen2.5`, `Phi-3.5`), 5 checkpoints, 7 execution runs, and 88,960 total inference records** (aggregate evaluations across shared synthetic prompt sets rather than 88,960 unique prompts), we observe three consistent empirical patterns. First, on unseen compositional combinations (`Task C`, $K=32$), accuracy under `REP-1 x OUT-PAIR` (`COND-1`) reaches `0.8078` (`Phi-3.5-mini`, `fp16`), `0.9437` (`Qwen2.5-3B`, `fp16`), and `0.9703` (`Qwen2.5-7B`, `4-bit NF4`), whereas accuracy under the information-equivalent $\mathrm{GL}(4,\mathbb{F}_2)$-mixed `REP-3 x OUT-PAIR` (`COND-4`) remains near zero (`0.0047`–`0.0453`), even as within-class generalization (`Task B-seen`) rises to `0.7281`–`0.7625`. Second, all tested frozen LLMs remain non-superior to the non-LLM factorized reference `CTRL-06G` (`1.0000` on `COND-1`, `0.0000` on `COND-4`), yielding $G_{\mathrm{factorized}} \le 0$ across every run and refuting claims of LLM-exclusive decoding capability. Third, in a same-checkpoint 3-way control on `Qwen2.5-3B-Instruct` (`T4 fp16` vs. `A100-80GB fp16` vs. `A100-40GB 4-bit NF4`), primary `COND-1`/`COND-4` seed-level metrics agree identically across `T4` and `A100-80GB` (difference `0.0000`), while `4-bit NF4` preserves the Regex representation boundary (`+0.8328`) yet reduces Strict Exact Match on `COND-1 K=32 Task C` by `52.19` percentage points (`0.8953 -> 0.3734`); cell-level analysis ($N=640$) decomposes this drop into `6.56pt` (`12.6%`) Regex accuracy loss and `45.63pt` (`87.4%`) format-compliance drift driven by `"Output: "` prefix echoing (`31 -> 323` items, `10.42x`). A pre-registered human evaluation protocol (`Cycle 1B-B`) is finalized but not yet executed (`NOT_TESTED`).

---

## 1. Introduction and Related Work

A central question in evaluating frozen language models is why learners that succeed at in-context induction under one encoding of a task fail sharply under an information-theoretically equivalent re-encoding. When two input representations are linked by a bijection, Shannon mutual information $I(M; X)$ is strictly invariant; any performance divergence therefore reflects the inductive bias of the learner and the structure of the output interface rather than information loss. In the context of multi-agent safety and covert-channel analysis, distinguishing genuine cryptographic secrecy from representation-dependent learner failure is equally critical: a transformation that causes a frozen LLM to fail near chance may remain trivially invertible by a classical algorithm with access to the public specification.

### 1.1 Relationship to Prior Literature (12-Paper Synthesis)

Our evaluation builds on five established lines of research, synthesized across 12 primary papers (full audit matrix in `docs/RELATED_WORK.md` and `audits/literature_fulltext_audit_matrix.md`):

1. **Discrete In-Context Learning and $\mathbb{F}_2$ Parity Limits.** Bhattamishra et al. (ICLR 2024 Oral; [OpenReview](https://openreview.net/forum?id=ekeyCgeRfC), [arXiv HTML](https://arxiv.org/html/2310.03016)) evaluated Transformers and compared sequence models trained from scratch, as well as frozen LLMs (e.g., Llama-2, GPT-4), on discrete Boolean function classes including conjunctions, disjunctions, decision lists, halfspaces, and $\mathbb{F}_2$ parity / sparse parity. Under their tested experimental conditions, Transformers and compared sequence models failed to learn parity in-context (remaining near chance and losing to Gaussian elimination), while frozen LLMs often performed comparably to nearest-neighbor baselines on low-dimensional discrete tasks. Crucially, this finding represents an *empirical limitation under tested experimental conditions rather than a general impossibility theorem*. Our `COND-4` ($\mathrm{GL}(4,\mathbb{F}_2)$ mixing) condition directly extends this known empirical phenomenon into a controlled, information-preserving contrast against coordinate-factorized inputs (`COND-1`) and factorized non-LLM references (`CTRL-06G`).
2. **In-Context Substitution Ciphers.** Fang et al. (2025; [arXiv HTML](https://arxiv.org/html/2504.19395v2)) contrasted bijective substitution ciphers against non-bijective noise mappings to separate implicit task retrieval from genuine in-context learning in frozen LLMs. Korrapati et al. (2025; [arXiv HTML](https://arxiv.org/html/2508.10235v1)) studied scratch-trained Transformers breaking monoalphabetic substitution ciphers over natural-language text (OpenWebText). In contrast to both, our benchmark removes natural-language frequency statistics via a uniform 16-class synthetic prior, compares two *bijective* encodings (`REP-1` vs. `REP-3`) directly, and evaluates frozen open-weight LLMs alongside deterministic non-LLM references.
3. **Counterfactual and Surface-Representation Fragility.** Wu et al. (NAACL 2024; [ACL Anthology](https://aclanthology.org/2024.naacl-long.47/)) and Mirzadeh et al. (ICLR 2025; [arXiv](https://arxiv.org/abs/2410.05229)) demonstrated substantial LLM accuracy degradation and variance inflation under counterfactual rule edits and symbolic template perturbations. Our protocol complements these studies by using exact algebraic bijections over $\mathbb{F}_2^4$ and explicitly separating memorization (`Task A`), within-class generalization (`Task B-seen`), and unseen compositional generalization (`Task C`).
4. **Compositional Generalization.** Lake and Baroni (ICML 2018, SCAN; [PMLR](https://proceedings.mlr.press/v80/lake18a.html)), Keysers et al. (ICLR 2020, CFQ; [OpenReview](https://openreview.net/forum?id=SygcCnNKwr)), and Kim and Linzen (EMNLP 2020, COGS; [ACL Anthology](https://aclanthology.org/2020.emnlp-main.731/)) established systematicity failures in neural sequence models on linguistic and semantic-parsing benchmarks. Our design uses a partial two-axis contrast (not a full factorial design) varying input representation and output format independently on a minimal discrete latent space.
5. **ICL Theory, Symbol Tuning, and AI Covert Communication.** Garg et al. (NeurIPS 2022; [NeurIPS](https://proceedings.neurips.cc/paper_files/paper/2022/hash/c529dba08a146ea8d6cf715ae8930cbe-Abstract-Conference.html)) and Akyürek et al. (ICLR 2023; [OpenReview](https://openreview.net/forum?id=0g0X4H8yN4I)) analyzed continuous-function ICL in scratch-trained Transformers; Wei et al. (EMNLP 2023; [arXiv](https://arxiv.org/abs/2305.08298)) introduced fine-tuning with neutral symbol labels; and Motwani et al. (NeurIPS 2024; [arXiv](https://arxiv.org/abs/2402.07510)) examined steganographic collusion among AI agents. Our work instead targets inference-only frozen LLMs under public specifications and keyless impossibility bounds.

### 1.2 Explicit Separation of Known Phenomena vs. Integrated Contributions

We explicitly **do not** claim $\mathbb{F}_2$ parity ICL difficulty, representation fragility, or compositional generalization failure as novel discoveries—each is documented in the prior work cited above. Instead, we restrict our candidate contributions to three integrated, reproducible elements:

1. **Four-Axis Unified Evaluation Protocol on a Shared Latent Task:** Integrating information-preserving input bijections (`REP-1` vs. `REP-3`), output-format separation (`OUT-PAIR` vs. `OUT-INDEX`), non-LLM deterministic references (`CTRL-06A..06G`), and authentication/governance auditing into one public, pinned-revision benchmark.
2. **Cross-Family Separation of Within-Class vs. Compositional Generalization (88,960 Inference Records):** Demonstrating across 3 model families (`SmolLM2`, `Qwen2.5`, `Phi-3.5`), 5 checkpoints, and 7 execution runs that within-class generalization (`Task B-seen`) rises substantially under $\mathrm{GL}(4,\mathbb{F}_2)$ mixing while unseen compositional generalization (`Task C`) remains near zero, with strict non-superiority to `CTRL-06G` ($G_{\mathrm{factorized}} \le 0$).
3. **Cell-Level Decomposition of Quantization Format Drift Under Matched-Generation Hardware:** Showing via a 3-way `Qwen2.5-3B` control (`T4 fp16` vs. `A100-80GB fp16` vs. `A100-40GB 4-bit NF4`) that hardware differences produce `0.0000` shift on primary `COND-1`/`COND-4` seed aggregates, whereas `4-bit NF4` induces a `-52.19pt` Strict Exact Match drop decomposed into `6.56pt` Regex accuracy loss and `45.63pt` (`87.4%`) `"Output: "` prefix-echo expansion (`31 -> 323` items, `10.42x`).

---

## 2. Formal Boundaries and Limitations

### 2.1 Latent Space and Information-Preserving Transformations

Let the latent message be $M = (a, b) \in \{0, 1, 2, 3\}^2$, uniformly distributed over 16 classes ($H(M) = 4\text{ bits}$), with class index $y = 4a + b \in \{0, \dots, 15\}$ and binary vector representation $u(M) \in \mathbb{F}_2^4$. Each observation $X$ consists of a discrete symbol vector generated by a deterministic encoding $f_{\mathrm{rep}}(M)$ plus neutral surface carriers:

- **`REP-1` (Factorized / Coordinate-Separated):** Encodes $a$ and $b$ into disjoint surface coordinates (`S0`, `S1`), preserving axis-aligned factor structure ($I(M; X) = 4\text{ bits}$).
- **`REP-2` (Nominal Control):** Maps each class index $y$ to an unstructured nominal identifier without factorized coordinates, serving as an unidentifiable-combination control for unseen $(a, b)$ pairs.
- **`REP-3` ($\mathrm{GL}(4,\mathbb{F}_2)$ Linearly Mixed):** Applies an invertible binary matrix $G \in \mathrm{GL}(4,\mathbb{F}_2)$ to $u(M)$ before mapping to surface tokens. Because $G$ is bijective over $\mathbb{F}_2^4$, $I(M; X_{\mathrm{REP-3}}) = I(M; X_{\mathrm{REP-1}}) = 4\text{ bits}$ identically.

Outputs are requested in two formats: **`OUT-PAIR`** (`A=<0-3>, B=<0-3>`) and **`OUT-INDEX`** (`C00`..`C15`). Combining these yields four core conditions: `COND-1` (`REP-1 x OUT-PAIR`), `COND-2` (`REP-1 x OUT-INDEX`), `COND-3` (`REP-2 x OUT-NOMINAL`), and `COND-4` (`REP-3 x OUT-PAIR`).

### 2.2 Non-LLM Reference Baselines and Cryptographic Distinction

To prevent overclaiming LLM-exclusive capabilities or cryptographic security, every condition is benchmarked against deterministic non-LLM references calibrated in Cycle 1B-A1R:

- **`CTRL-06A` (Public-Specification Decoder, $O_1\text{-Alg}$):** Given the public encoding rule (including $G^{-1}$ over $\mathbb{F}_2^4$), achieves `1.0000` accuracy on `COND-1`, `COND-2`, and `COND-4`.
- **`CTRL-06G` (Factorized Linear Reference, $O_1\text{-Keyless}$):** Fits independent factorized decoders over the $K$ in-context exemplars without knowing $G$. At $K=32$ `Task C`, `CTRL-06G` achieves `1.0000` on `COND-1` and `COND-2`, `0.0016` on `COND-3`, and `0.0000` on `COND-4`.

We define the factorized non-exclusivity gap as $G_{\mathrm{factorized}} = A_{\mathrm{LLM}} - A_{\mathrm{CTRL\text{-}06G}}$ on `COND-1 K=32 Task C`. Under our keyless impossibility framework (Theorems B1–B4 in `docs/BOUNDARY_MAP.md`), any encoding with a public specification provides **zero cryptographic secrecy** against an algorithmic observer (`CTRL-06A = 1.0000`). Consequently, LLM accuracy collapse on `COND-4` reflects a shared factorized inductive-bias boundary—not cryptographic security.

---

## 3. Controlled Synthetic Evaluation

### 3.1 Split Design and Generalization Axes

Each of 10 random task seeds (`201..210`) partitions the 16 latent classes into 12 seen classes (providing $K \in \{0, 16, 32\}$ in-context exemplars) and 4 held-out unseen $(a, b)$ combinations (one per $a$ and $b$ marginal so every marginal value is observed in context). Evaluation items are strictly partitioned into four tasks:

- **`Task Z` ($K=0$):** Zero-shot baseline with no in-context exemplars (64 items/seed).
- **`Task A` (Memorization):** Exact exemplar inputs repeated from context (16 items/seed).
- **`Task B-seen` (Within-Class Generalization):** Novel surface inputs belonging to *seen* latent classes (32 items/seed).
- **`Task C` (Compositional Generalization):** Novel inputs belonging to the 4 *unseen* $(a, b)$ combinations (64 items/seed; 640 items/condition at $K=32$).

### 3.2 Models, Governance, and Dual Scoring Protocol

All LLM runs are strictly **inference-only** (`model.eval()`, `torch.no_grad()`, greedy decoding `do_sample=False`, `max_new_tokens=16`, zero parameter updates). Beginning with Cycle 1B-A3, every experiment enforces **two-commit separation** (Commit 1 locks predictions, prompt SHA-256 manifest, Colab runner, and CPU evaluator prior to GPU execution; Commit 2 records raw `.json.gz` logs and automated verdicts with zero diff on Commit 1 files) and explicit **Hugging Face `revision` SHA pinning**.

In total, Cycles 1B-A2 through 1B-A4b cover **3 model families (`SmolLM2`, `Qwen2.5`, `Phi-3.5`), 5 distinct checkpoints, 7 execution runs, and 88,960 total inference records** (`31,360` in 1B-A2 across $K \in \{0, 8, 16, 32\}$; `23,040` in 1B-A3; `23,040` in 1B-A4; and `11,520` in 1B-A4b across $K \in \{0, 16, 32\}$). Note that `88,960` is the aggregate count of inference records across shared synthetic prompt sets and execution runs, not 88,960 independent unique prompts. Every record is scored under two complementary metrics:

- **Regex Match:** Extracts the first valid `A=<0-3>, B=<0-3>` or `C00`..`C15` pattern from `raw_output`.
- **Strict Exact Match:** Requires `raw_output.strip() == target.strip()` with zero extraneous prefix, suffix, or formatting tokens.

---

## 4. Within-Class vs. Compositional Generalization

Table 1 (generated directly from immutable evaluation JSONs in [`paper/tables/master_summary_table.md`](tables/master_summary_table.md)) and Figures 1 and 3 summarize all 7 execution runs alongside `CTRL-06G`.

![Figure 1: Representation Boundary and Within-Class vs. Compositional Generalization](figures/fig1_representation_and_generalization.png)

### 4.1 Representation Boundary Across Three Model Families

Across all three model families and five checkpoints, replacing coordinate-factorized inputs (`COND-1`) with information-equivalent $\mathrm{GL}(4,\mathbb{F}_2)$-mixed inputs (`COND-4`) causes compositional generalization (`K=32 Task C`, Regex) to drop to near zero:

- **`SmolLM2-1.7B` (`fp16`, T4):** `COND-1 = 0.1313` vs. `COND-4 = 0.0516` (paired $\Delta = +0.0797$, 95% t-CI `[0.0358, 0.1236]`).
- **`Qwen2.5-1.5B` (`fp16`, T4):** `COND-1 = 0.5437` vs. `COND-4 = 0.0063` ($\Delta = +0.5375$ `[0.3981, 0.6769]`).
- **`Qwen2.5-3B` (`fp16`, T4 & A100-80GB):** `COND-1 = 0.9437` vs. `COND-4 = 0.0047` ($\Delta = +0.9391$ `[0.8709, 1.0072]*`, where the upper bound exceeds `1.0` solely due to applying a symmetric $df=9$ t-interval to a `[0, 1]`-bounded difference).
- **`Qwen2.5-7B` (`4-bit NF4`, T4):** `COND-1 = 0.9703` vs. `COND-4 = 0.0094` ($\Delta = +0.9609$ `[0.9391, 0.9828]`, Strict identical).
- **`Phi-3.5-mini-instruct` (`fp16`, A100-40GB, 3.8B):** `COND-1 = 0.8078` vs. `COND-4 = 0.0078` ($\Delta = +0.8000$ `[0.6822, 0.9178]`, Strict identical).

Changing only the output interface from factorized pairs (`COND-1`) to flat class indices (`COND-2`, identical `REP-1` inputs) produces a comparable bottleneck across families: `COND-1 - COND-2` equals `+0.4125` (`Qwen2.5-1.5B`), `+0.7078` (`Qwen2.5-3B fp16`), `+0.8141` (`Qwen2.5-7B NF4`), and `+0.7406` (`Phi-3.5-mini`).

### 4.2 Decoupling Within-Class Generalization (`Task B-seen`) from Compositional Generalization (`Task C`)

Figure 1(b) highlights a sharp dissociation under `COND-4` ($\mathrm{GL}(4,\mathbb{F}_2)$ mixing). Stronger checkpoints achieve substantial **within-class generalization** (`Task B-seen`: generalizing to novel surface inputs of seen classes)—reaching `0.4875` (`Qwen2.5-3B fp16`), `0.7281` (`Phi-3.5-mini fp16`), and `0.7625` (`Qwen2.5-7B NF4`). Yet across all of these runs, **unseen compositional generalization** (`Task C`) remains below `0.01` (`0.0047`, `0.0078`, and `0.0094`, yielding `B-seen - C` gaps up to `+0.7531`). Similarly, `Phi-3.5-mini` achieves `Task B-seen = 0.6719` on `COND-2` while scoring only `0.0672` on `Task C`.

### 4.3 Shot Scaling, Factor Asymmetry, and Non-Exclusivity vs. `CTRL-06G`

![Figure 3: Shot Scaling Curves Across K in {0, 16, 32}](figures/fig3_shot_scaling_curves.png)

Figure 3 shows that zero-shot accuracy (`K=0 Task Z`) remains low across all checkpoints (`0.0187`–`0.2859`) and does not rise monotonically with parameter count (`Qwen2.5`: `0.2859 -> 0.1422 -> 0.2141`). Performance on `COND-1` increases with in-context exemplars (`K=16, 32`), though we note that our observational design does not causally isolate pretraining priors from in-context induction. On `COND-1`, `K=16 -> 32` monotonicity is **Regex-only** for `Qwen2.5-3B fp16` (`0.9234 -> 0.9437` Regex vs. `0.9234 -> 0.8953` Strict), whereas `Phi-3.5-mini` is monotonic under both metrics (`0.7937 -> 0.8078`).

Attribute-level error diagnostics reveal a family-dependent asymmetry: on `COND-1 K=32 Task C`, `Qwen2.5` checkpoints err predominantly on attribute `b` (`Qwen2.5-3B fp16`: `a` 100% accurate, `a_ok_b_err = 0.056`, `a_err_b_ok = 0.000`), whereas `Phi-3.5-mini` is nearly symmetric (`a_ok_b_err = 0.0594`, `a_err_b_ok = 0.0422`). Crucially, every tested frozen LLM satisfies $G_{\mathrm{factorized}} \le 0$ (`-0.8688` to `-0.0297`) against `CTRL-06G = 1.0000`, confirming that no tested model exceeds a simple factorized non-LLM reference.

---

## 5. Quantization and Format Compliance

Because `Qwen2.5-7B` in Cycle 1B-A3 required `4-bit NF4` quantization (`bitsandbytes`, `bs=16`) on a T4 GPU, we conducted a controlled same-checkpoint 3-way study on `Qwen/Qwen2.5-3B-Instruct` (`pinned_revision = aa8e72537993ba99e69dfaafa59ed015b17504d1`, fixed `bs=32`, `oom=0`) comparing: (i) `T4 fp16` (Cycle 1B-A3), (ii) `A100-80GB fp16` (Cycle 1B-A4b), and (iii) `A100-40GB 4-bit NF4` (Cycle 1B-A4).

![Figure 2: Same-Checkpoint 3-Way Quantization Comparison and Cell-Level Decomposition](figures/fig2_quantization_format_decomposition.png)

### 5.1 Hardware Reproducibility (`T4 fp16` vs. `A100-80GB fp16`)

Across the primary evaluation metrics (`COND-1` and `COND-4` at `K=32 Task C`), seed-level aggregates between `T4 fp16` and `A100-80GB fp16` match **identically** (difference `0.0000`, 95% t-CI `[0.0000, 0.0000]` across all 10 seeds for both Regex `0.94375` and Strict `0.8953125`, and `0.0046875` on `COND-4`). Minor non-zero differences appear on secondary conditions (`COND-2`: `0.2359 -> 0.2328`; `COND-3`: `0.0703 -> 0.0719`; total Regex-vs-Strict diffs `62` vs. `63` out of `11,520`), so we characterize this strictly as exact seed-aggregate agreement on primary metrics rather than bit-identical full-output equivalence.

### 5.2 Matched-Generation Quantization Comparison and Cell-Level Decomposition

Comparing `A100-40GB 4-bit NF4` against `A100-80GB fp16`:

- **Regex Representation Boundary Preserved:** Both runs maintain Regex `COND-1 - COND-4 >= +0.70` (`+0.9391` for `fp16` vs. `+0.8328` for `4-bit NF4`), with a moderate Regex drop of `-0.0656` (`95% t-CI [-0.1100, -0.0213]`) on `COND-1 K=32 Task C` and `COND-4` remaining below `0.05` (`0.0453` vs. `0.0047`).
- **Sharp Strict Exact Match Drop (`-52.19pt`):** Strict Exact Match on `COND-1 K=32 Task C` drops from `0.8953` (`573/640`) to `0.3734` (`239/640`), a paired difference of `-0.5219` (`95% t-CI [-0.7121, -0.3317]`).
- **Exact Cell-Level Decomposition ($N=640$, Figure 2b):** Within the `COND-1, K=32, Task C` cell, the `52.19pt` (`-334/640`) Strict drop decomposes cleanly into:
  1. **Regex accuracy loss:** `6.56pt` (`604 -> 562`, `-42/640`, **`12.6%`** of total drop).
  2. **Regex–Strict gap expansion:** `45.63pt` (`31 -> 323`, `+292/640`, **`87.4%`** of total drop).
  Every single Regex-pass / Strict-fail item in this cell—`31/31` (`100%`) under `A100-80GB fp16` and `323/323` (`100%`) under `A100-40GB 4-bit NF4`—is an exact `"Output: "` prefix echo (e.g., `"Output: A=1, B=3"` instead of `"A=1, B=3"`), representing a **`10.42x`** cell-level increase (distinct from the full 11,520-record all-condition aggregate of `63 -> 701` prefix items, `11.13x`, plus `3` multiline outputs).

**Causal Limitation (`C1BA4B-P03: PASS_WITH_CAUSAL_LIMITATION`):** Reducing the GPU generation gap strongly supports format-compliance degradation under the NF4 quantization condition. However, because VRAM capacity (`40GB` vs. `80GB`) and runtime implementation differences (`bitsandbytes` NF4 kernels vs. native `fp16`) are not completely decoupled, we distinguish this controlled empirical finding from strict single-factor causal identification of quantization alone.

---

## 6. Human Evaluation Protocol (`Cycle 1B-B`, Pre-Registered / Pending Execution)

> **Execution Status**: **`NOT_TESTED` (Pending Participant Execution)**. No general-participant human data have been collected or analyzed in this draft; LLM results must not be used to infer human ($O_0$) cognitive boundaries.

To enable a future direct measurement of the human–LLM cognitive gap $G_H = A_{\mathrm{LLM}} - A_{\mathrm{human}}$ on identical items, we pre-registered and audited an offline, single-file HTML human pilot instrument (`experiments/cycle_1b_b/human_pilot_app.html`, v2.0; manifest `human_pilot_v2_manifest.json`) together with a single-source matched-item scorer (`evaluate_cycle1b_b_human_pilot.py`). Key audited safeguards include:

1. **Balanced 4-Class Sampling:** 32 evaluation items per participant across four fixed blocks (`B1`: `REP-1` blind; `B2`: `REP-3` blind; `B3`: `REP-2` blind; `B4`: `REP-1` rule-disclosed), balanced across latent classes without leaking decoding rules in `B1`–`B3`.
2. **Exact Matched-Item Alignment:** Every human item carries an immutable `source_prompt_id` linked by SHA-256 to `cycle1b_a2_prompts_compact.json.gz`, allowing exact paired comparison against frozen LLM records.
3. **Contamination Quarantine:** Developer self-test runs (`DEV-SELF-*`) are structurally excluded from participant scoring, and answer keys are stored separately from the client HTML.

---

## 7. Limitations, Safety, and Reproducibility

### 7.1 Scope and Methodological Limitations
1. **Finite Model and Task Scope:** Our empirical findings cover 3 model families, 5 checkpoints, and 7 execution runs on a single 4-bit uniform synthetic task. They do not establish universal scaling laws across all LLMs or natural-language tasks.
2. **Pretraining Priors vs. In-Context Induction:** Although `K=0` accuracy is low and performance increases at `K=16, 32`, observational inference alone does not causally separate latent pretraining priors from in-context algorithm execution.
3. **Quantization and Hardware Confounds:** `Qwen2.5-7B` was evaluated only under `4-bit NF4` (`bs=16`), `Qwen2.5-1.5B` and `SmolLM2-1.7B` (Cycle 1B-A2) were run prior to explicit HF `revision` pinning, and the 3B A100 contrast spans `40GB` vs. `80GB` variants (`PASS_WITH_CAUSAL_LIMITATION`).
4. **Non-Exhaustive Literature Audit:** Our 12-paper synthesis (`docs/RELATED_WORK.md`) is based on public PDFs, OpenReview, arXiv HTML, and ACL Anthology texts rather than an exhaustive systematic review of all appendices and adjacent subfields.
5. **Unexecuted Human Baseline:** Real human ($O_0$) evaluation (`Cycle 1B-B`) remains `NOT_TESTED`.

### 7.2 Dual-Use Safety Boundary
This study strictly evaluates **defensive and analytical boundaries** of representation dependence using synthetic 4-bit tasks and public specifications. It explicitly **prohibits and excludes** training, fine-tuning, or optimizing LLMs for covert communication, steganographic evasion, or real-world monitor bypass. All empirical results demonstrate non-exclusivity ($G_{\mathrm{factorized}} \le 0$) and trivial classical invertibility (`CTRL-06A = 1.0000`), reinforcing that representation-induced LLM failure must not be mistaken for cryptographic secrecy.

### 7.3 Reproducibility and Artifact Provenance

All code, manifests, pinned predictions, raw compressed inference logs, and automated scoring scripts are publicly archived in `https://github.com/genta2223/llm-covert-boundary` with `AST assert == 0` and 32/32 unit-test verification (`experiments/cycle1_cpu_harness.py --self-test`).

| Milestone | Commit SHA (`origin/main`) | Role |
|---|---|---|
| Cycle 1B-A2 Results | `fe837fa9b806947c747f6585a6c4d8252d92ee2b` | `Qwen2.5-1.5B` & `SmolLM2-1.7B` (`31,360` records) |
| Cycle 1B-A3 Pre-Exec / Results | `60ac9558...` / `acbfa4a85ec233ce676d61ef63d349b393172352` | `Qwen2.5-3B fp16` & `7B NF4` (`23,040` records) |
| Cycle 1B-A4 Pre-Exec / Results | `ac17a0d4...` / `da5ae28d3ce3da8735c34776287ad4ac3577975b` | `Qwen2.5-3B NF4` & `Phi-3.5-mini fp16` (`23,040` records) |
| Cycle 1B-A4b Pre-Exec / Results | `a92a8f30...` / `2cb1d80c891bac44cd935143cd9d21035588999a` | `Qwen2.5-3B fp16` A100-80GB control (`11,520` records) |
| Closure Audit & G06 Literature | `1243cf04...` / `6a5063a2a1a96d761f4adbf7bb14ff0a53e513c6` | Cell-level decomposition & 12-paper `RELATED_WORK.md` |

**One-Command CPU Figure & Table Reproduction:**
```bash
python experiments/cycle1_cpu_harness.py --self-test
python paper/build_paper_figures.py
```

---

## Appendix A: Master Summary Table (Single-Source Extract)

All numeric values in Sections 4 and 5 match `paper/tables/master_summary_table.md`, generated programmatically from `results/cycle_1b/cycle1b_a{2,3,4,4b}_llm_evaluation_results.json`:

| Run (Model / Precision / GPU) | Cycle | Records | `COND-1` K32 C (Regex) | `COND-1` K32 C (Strict) | `COND-2` K32 C | `COND-3` K32 C | `COND-4` K32 C (Regex) | `COND-4` K32 B-seen | `COND-1 - COND-4` (Regex) | $G_{\mathrm{factorized}}$ |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `SmolLM2-1.7B` (`fp16`, T4) | 1B-A2 | 15,680 | `0.1313` | `0.1313` | `0.0406` | `0.0250` | `0.0516` | `0.1656` | `+0.0797` | `-0.8688` |
| `Qwen2.5-1.5B` (`fp16`, T4) | 1B-A2 | 15,680 | `0.5437` | `0.5437` | `0.1313` | `0.0000` | `0.0063` | `0.3156` | `+0.5375` | `-0.4563` |
| `Qwen2.5-3B` (`fp16`, T4) | 1B-A3 | 11,520 | `0.9437` | `0.8953` | `0.2359` | `0.0703` | `0.0047` | `0.4875` | `+0.9391` | `-0.0563` |
| `Qwen2.5-3B` (`fp16`, A100-80G) | 1B-A4b | 11,520 | `0.9437` | `0.8953` | `0.2328` | `0.0719` | `0.0047` | `0.4906` | `+0.9391` | `-0.0563` |
| `Qwen2.5-3B` (`4-bit NF4`, A100-40G) | 1B-A4 | 11,520 | `0.8781` | `0.3734` | `0.1078` | `0.0500` | `0.0453` | `0.3812` | `+0.8328` | `-0.1219` |
| `Qwen2.5-7B` (`4-bit NF4`, T4) | 1B-A3 | 11,520 | `0.9703` | `0.9703` | `0.1562` | `0.0578` | `0.0094` | `0.7625` | `+0.9609` | `-0.0297` |
| `Phi-3.5-mini` (`fp16`, A100-40G) | 1B-A4 | 11,520 | `0.8078` | `0.8078` | `0.0672` | `0.0078` | `0.0078` | `0.7281` | `+0.8000` | `-0.1922` |
| **`CTRL-06G` (Non-LLM Factorized Ref.)** | 1B-A1R | — | **`1.0000`** | `1.0000` | `1.0000` | `0.0016` | **`0.0000`** | `1.0000` | `+1.0000` | `0.0000` |
