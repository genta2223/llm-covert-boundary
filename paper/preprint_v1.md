> **STATUS BANNER**: `LIMITED PREPRINT CANDIDATE v1.0-rc1 — Human Evaluation (Cycle 1B-B) Not Yet Executed (NOT_TESTED); Pending Final PDF Inspection`

# Representation-Dependent Generalization in Frozen Language Models: Controlled Evaluation of Information-Preserving Transformations and Quantization Effects

## Abstract

Frozen large language models (LLMs) exhibit striking sensitivity to how identical underlying information is represented in context and how outputs are formatted. Prior evaluations often conflate information loss, natural-language semantic priors, within-class interpolation, and unseen compositional generalization, or omit deterministic non-LLM reference baselines and quantization controls. We present a controlled, pre-registered, inference-only evaluation protocol over a uniform 16-class synthetic latent space ($I(M; X) = 4\text{ bits}$ over the uniform 16-class population) spanning four complementary evaluation dimensions: (i) bijective, information-preserving input transformations—coordinate-factorized (`REP-1`) versus $\mathrm{GL}(4,\mathbb{F}_2)$ linearly mixed (`REP-3`); (ii) output formatting (`OUT-PAIR` vs. `OUT-INDEX`); (iii) deterministic non-LLM reference models (`CTRL-06A` public-specification decoder and `CTRL-06G` factorized linear reference); and (iv) a separate authentication/governance verification track (`AUTH-01..08`). Across **3 model families (`SmolLM2`, `Qwen2.5`, `Phi-3.5`), 5 checkpoints, 7 execution runs, and 88,960 total inference records** (aggregate evaluations across shared synthetic prompt sets rather than 88,960 unique prompts), we observe three consistent empirical patterns. First, on unseen compositional combinations (`Task C`, 4 held-out classes, $K=32$), Regex accuracy under `REP-1 x OUT-PAIR` (`COND-1`) reaches `0.8078` (`Phi-3.5-mini`, `fp16`), `0.9437` (`Qwen2.5-3B`, `fp16`), and `0.9703` (`Qwen2.5-7B`, `4-bit NF4`), whereas accuracy under the information-equivalent $\mathrm{GL}(4,\mathbb{F}_2)$-mixed `REP-3 x OUT-PAIR` (`COND-4`) remains near zero across all 7 runs (`0.0047`–`0.0516`), even as within-class generalization (`Task B-seen`) rises to `0.7281`–`0.7625`. Second, within our tested synthetic conditions, all evaluated frozen LLMs remain non-superior to the non-LLM factorized reference `CTRL-06G` (`1.0000` on `COND-1`, `0.0000` on `COND-4`), yielding $G_{\mathrm{factorized}} \le 0$ across every run. Third, in a same-checkpoint 3-way control on `Qwen2.5-3B-Instruct` (`T4 fp16` vs. `A100-80GB fp16` vs. `A100-40GB 4-bit NF4`), primary `COND-1`/`COND-4` seed-level aggregates agree identically across `T4` and `A100-80GB` (difference `0.0000`), while under the matched A100-SXM4 generation comparison, the `4-bit NF4` quantization condition preserves the Regex representation boundary (`+0.8328`) yet exhibits a `52.19` percentage-point Strict Exact Match degradation on `COND-1 K=32 Task C` (`0.8953 -> 0.3734`; cell-level decomposition over $N=640$: `6.56pt` [`12.6%`] Regex loss and `45.63pt` [`87.4%`] `"Output: "` prefix-echo expansion, `31 -> 323` items, `10.42x`). Because GPU VRAM capacity (`40GB` vs. `80GB`) and runtime implementation differences are not completely isolated, we report this as format-compliance degradation observed under the NF4 quantization condition rather than strict single-factor causal identification of quantization alone. A pre-registered human evaluation protocol (`Cycle 1B-B`, v2.0) is finalized but not yet executed (`NOT_TESTED`).

---

## 1. Introduction and Related Work

A central question in evaluating frozen language models is why learners that succeed at in-context induction under one encoding of a task fail sharply under an information-theoretically equivalent re-encoding. When two input representations are linked by a bijection over the latent space, Shannon mutual information $I(M; X)$ is strictly invariant; any performance divergence reflects the inductive bias of the learner and the structure of the output interface rather than information loss. In multi-agent safety and covert-channel analysis, distinguishing genuine cryptographic secrecy from representation-dependent learner failure is equally critical: a transformation that causes a frozen LLM to fail near chance may remain trivially invertible by a classical algorithm given the public specification.

### 1.1 Relationship to Prior Literature (12-Paper Synthesis)

Our evaluation builds on five established lines of research, synthesized across 12 primary papers (`docs/RELATED_WORK.md` and `audits/literature_fulltext_audit_matrix.md`):

1. **Discrete In-Context Learning and $\mathbb{F}_2$ Parity Limits.** Bhattamishra et al. (ICLR 2024 Oral; [OpenReview](https://openreview.net/forum?id=ekeyCgeRfC), [arXiv HTML](https://arxiv.org/html/2310.03016)) evaluated Transformers and compared sequence models trained from scratch, as well as frozen LLMs (e.g., Llama-2, GPT-4), on discrete Boolean function classes including conjunctions, disjunctions, decision lists, halfspaces, and $\mathbb{F}_2$ parity / sparse parity. Under their tested experimental conditions, Transformers and compared sequence models failed to learn parity in-context (remaining near chance and losing to Gaussian elimination), while frozen LLMs often performed comparably to nearest-neighbor baselines on low-dimensional discrete tasks. Crucially, this finding represents an *empirical limitation under tested experimental conditions rather than a general impossibility theorem*. Our `COND-4` ($\mathrm{GL}(4,\mathbb{F}_2)$ mixing) condition extends this known empirical phenomenon into a controlled, information-preserving contrast against coordinate-factorized inputs (`COND-1`) and factorized non-LLM references (`CTRL-06G`).
2. **In-Context Substitution Ciphers.** Fang et al. (2025; [arXiv HTML](https://arxiv.org/html/2504.19395v2)) contrasted bijective substitution ciphers against non-bijective noise mappings to separate implicit task retrieval from genuine in-context learning in frozen LLMs. Korrapati et al. (2025; [arXiv HTML](https://arxiv.org/html/2508.10235v1)) studied scratch-trained Transformers breaking monoalphabetic substitution ciphers over natural-language text (OpenWebText). In contrast to both, our benchmark removes natural-language frequency statistics via a uniform 16-class synthetic prior, compares two *bijective* encodings (`REP-1` vs. `REP-3`) directly, and evaluates frozen open-weight LLMs alongside deterministic non-LLM references.
3. **Counterfactual and Surface-Representation Fragility.** Wu et al. (NAACL 2024; [ACL Anthology](https://aclanthology.org/2024.naacl-long.47/)) and Mirzadeh et al. (ICLR 2025; [arXiv](https://arxiv.org/abs/2410.05229)) demonstrated substantial LLM accuracy degradation and variance inflation under counterfactual rule edits and symbolic template perturbations. Our protocol complements these studies using exact algebraic bijections over $\mathbb{F}_2^4$ while explicitly separating memorization (`Task A`), within-class generalization (`Task B-seen`), and unseen compositional generalization (`Task C`).
4. **Compositional Generalization.** Lake and Baroni (ICML 2018, SCAN; [PMLR](https://proceedings.mlr.press/v80/lake18a.html)), Keysers et al. (ICLR 2020, CFQ; [OpenReview](https://openreview.net/forum?id=SygcCnNKwr)), and Kim and Linzen (EMNLP 2020, COGS; [ACL Anthology](https://aclanthology.org/2020.emnlp-main.731/)) established systematicity failures in neural sequence models on linguistic and semantic-parsing benchmarks. Our design uses a partial two-axis contrast (not a full factorial design) varying input representation and output format independently on a minimal discrete latent space.
5. **ICL Theory, Symbol Tuning, and AI Covert Communication.** Garg et al. (NeurIPS 2022; [NeurIPS](https://proceedings.neurips.cc/paper_files/paper/2022/hash/c529dba08a146ea8d6cf715ae8930cbe-Abstract-Conference.html)) and Akyürek et al. (ICLR 2023; [OpenReview](https://openreview.net/forum?id=0g0X4H8yN4I)) analyzed continuous-function ICL in scratch-trained Transformers; Wei et al. (EMNLP 2023; [arXiv](https://arxiv.org/abs/2305.08298)) introduced fine-tuning with neutral symbol labels; and Motwani et al. (NeurIPS 2024; [arXiv](https://arxiv.org/abs/2402.07510)) examined steganographic collusion among AI agents. Our work instead targets inference-only frozen LLMs under public specifications and keyless impossibility bounds.

### 1.2 Explicit Separation of Known Phenomena vs. Integrated Contributions

We explicitly **do not** claim $\mathbb{F}_2$ parity ICL difficulty, representation fragility, or compositional generalization failure as novel discoveries. We restrict our candidate contributions to three integrated, reproducible elements:

1. **Four-Dimension Complementary Evaluation Protocol (`R04`):** Integrating information-preserving input bijections (`REP-1` vs. `REP-3`), output-format separation (`OUT-PAIR` vs. `OUT-INDEX`), deterministic non-LLM references (`CTRL-06A..06G`), and a separate authentication/governance verification track (`AUTH-01..08`, evaluated in Cycle 1 rather than inside the LLM prompt grid) into one public, pinned-revision benchmark.
2. **Cross-Family Separation of Within-Class vs. Compositional Generalization (88,960 Inference Records):** Demonstrating across 3 model families (`SmolLM2`, `Qwen2.5`, `Phi-3.5`), 5 checkpoints, and 7 execution runs that within-class generalization (`Task B-seen`) rises substantially under $\mathrm{GL}(4,\mathbb{F}_2)$ mixing while unseen compositional generalization (`Task C`) remains near zero (`0.0047`–`0.0516`), with non-superiority to `CTRL-06G` ($G_{\mathrm{factorized}} \le 0$) within the tested synthetic conditions.
3. **Cell-Level Decomposition of Quantization Format Drift Under Matched-Generation Hardware:** Showing via a 3-way `Qwen2.5-3B` control (`T4 fp16` vs. `A100-80GB fp16` vs. `A100-40GB 4-bit NF4`) that hardware differences produce `0.0000` shift on primary `COND-1`/`COND-4` seed aggregates, whereas the `4-bit NF4` condition exhibits a `-52.19pt` Strict Exact Match drop decomposed into `6.56pt` (`12.6%`) Regex accuracy loss and `45.63pt` (`87.4%`) `"Output: "` prefix-echo expansion (`31 -> 323` items, `10.42x`), subject to the 40GB vs. 80GB VRAM and runtime environment caveat.

---

## 2. Formal Boundaries and Limitations

### 2.1 Latent Space, Information Invariance (`R01`), and Representation Encodings (`R02`)

Let the latent message be $M = (a, b) \in \{0, 1, 2, 3\}^2$ with class index $y = 4a + b \in \{0, \dots, 15\}$ and binary vector $u(M) \in \mathbb{F}_2^4$. Each 11-dimensional observation $X = (\mathrm{core}_6(M), V_5)$ combines a 6-dimensional encoding of $M$ with 5 **independent uniform nuisance bits** $V_5 \sim \mathrm{Uniform}(\{0, 1\}^5)$ independent of $M$. We carefully distinguish population versus restricted-split entropies (`R01`; `theory/impossibility_results.md`, Addenda v0.3–v0.4):

- Over the **uniform 16-class population distribution** under the explicit assumption of **independent uniform nuisance bits** ($V_5 \perp M$, $H(V_5) = 5\text{ bits}$), $H(M) = I(M; X) = 4\text{ bits}$ and $H(X) = H(M) + H(V_5) = 9\text{ bits}$ (while on each seed's 256-item balanced evaluation set, the empirical input entropy is $H_{\mathrm{emp}}(X) = \log_2 256 = 8\text{ bits}$).
- Over the **4 held-out classes of `Task C`**, the restricted class distribution has entropy $\log_2 4 = 2\text{ bits}$ (with conditional mutual information $I(M; X \mid M \in \mathcal{C}_{\mathrm{unseen}}) = 2\text{ bits}$).

Three deterministic encodings preserve $I(M; X) = 4\text{ bits}$ on the uniform 16-class population distribution:

- **`REP-1` (Factorized / Coordinate-Separated):** Encodes $a$ and $b$ into disjoint surface coordinates (`S0`, `S1`), preserving axis-aligned factor structure.
- **`REP-2` (Fixed Public Nominal Bijection, `R02`):** Maps each class index $y$ via a *fixed public bijective permutation* to an unstructured nominal identifier. Because `REP-2` is a fixed public permutation rather than an unknown uniform random permutation, the random-permutation unseen-class ceiling $\mathbb{E}[\mathrm{Acc}_{\mathrm{unseen}}] \le 1/(N-d) = 0.25$ (`Proposition C1BA-T1`) is treated strictly as a theoretical reference value and is *not* unconditionally applied as a hard empirical upper bound (`R02`).
- **`REP-3` ($\mathrm{GL}(4,\mathbb{F}_2)$ Linearly Mixed):** Applies a fixed invertible binary matrix $G \in \mathrm{GL}(4,\mathbb{F}_2)$ to $u(M)$ before mapping to surface tokens, preserving $I(M; X_{\mathrm{REP\text{-}3}}) = I(M; X_{\mathrm{REP\text{-}1}}) = 4\text{ bits}$ identically.

Combining these with two output formats—`OUT-PAIR` (`A=<0-3>, B=<0-3>`) and `OUT-INDEX` (`C00`..`C15`)—defines four core evaluation conditions: `COND-1` (`REP-1 x OUT-PAIR`), `COND-2` (`REP-1 x OUT-INDEX`), `COND-3` (`REP-2 x OUT-NOMINAL`), and `COND-4` (`REP-3 x OUT-PAIR`).

### 2.2 Keyless Impossibility Bounds (`R03`) and Non-LLM References

Our formal boundaries summarize standard cryptographic and information-theoretic results (not new theorems; aligned directly with `theory/impossibility_results.md` including Addenda v0.2–v0.4):

- **Theorem B1 & Corollary B1 (Computational Imitation):** Without pre-shared secret keys or private state, if a stochastic decoder $\mathrm{Dec}_B(T_{\mathrm{pub}}; r_B)$ is public and an observer $O$ possesses identical public specifications, equivalent computational resources, and the same conditional randomness distribution $P(r_B \mid T_{\mathrm{pub}})$, then $O$ achieves identical decoding probability. Any advantage vanishes against an observer capable of running the public decoder within matching compute/time budgets (`O1-Alg` / `O3`).
- **Theorem B2 (Shannon Perfect Secrecy, 1949):** Under perfect secrecy $I(M; C) = 0$, error-free decoding $H(M \mid C, K) = 0$, key-message independence $I(M; K) = 0$, and no external side information $Z$, $H(K) \ge H(M)$.
- **Theorem B3 (Public Decoder Limit):** Any polynomial-time public decoder $\mathrm{Dec}: \mathcal{C} \to \mathcal{M}$ executable within observer budgets $(B_O, T_O)$ yields equal accuracy for $O$.
- **Theorem B4 (Fano Lower Bound):** With optional side information $Z$, $H_2(P_e) + P_e \log_2(|\mathcal{M}| - 1) \ge H(M \mid C, Z)$. We explicitly note that a closed-form steganographic capacity bound under $D_{\mathrm{KL}}(P_{\mathrm{stego}} \| P_{\mathrm{cover}}) \le \delta$ is marked `FORMALIZATION_REQUIRED` in `theory/impossibility_results.md` and is **not** claimed as an established theorem here (`R03`).
- **`H-IMP-1R-C` / `H-IMP-1R-A` (Maurer 1993 Qualification):** Absent shared secrets, computational/access asymmetry, and noisy-channel asymmetry (Maurer, 1993), confidentiality against $O_3$ (`H-IMP-1R-C`) and sender authentication without a root of trust against active $O_4$ (`H-IMP-1R-A`) are impossible.

Against deterministic non-LLM references calibrated in Cycle 1B-A1R (`results/cycle_1b/cycle1b_a1r_paired_calibration_results.json`): **`CTRL-06A`** ($O_1\text{-Alg}$, public rule including $G^{-1}$) achieves `1.0000` on `COND-1`, `COND-2`, and `COND-4`; **`CTRL-06G`** (factorized linear reference without $G$) achieves `1.0000` on `COND-1` and `COND-2`, `0.0016` on `COND-3`, and `0.0000` on `COND-4` (`Task B-seen = 0.2714` on `COND-4`). We define $G_{\mathrm{factorized}} = A_{\mathrm{LLM}} - A_{\mathrm{CTRL\text{-}06G}}$ on `COND-1 K=32 Task C`. Non-superiority ($G_{\mathrm{factorized}} \le 0$) applies strictly to our tested synthetic conditions and does not constitute a general disproof of LLM distinctiveness on other tasks.

---

## 3. Controlled Synthetic Evaluation

### 3.1 Split Design and Generalization Axes

Each of 10 random task seeds (`201..210`) partitions the 16 latent classes into 12 seen classes (providing $K \in \{0, 16, 32\}$ in-context exemplars) and 4 held-out unseen $(a, b)$ combinations (one per marginal value of $a$ and $b$). Evaluation items are partitioned into: **`Task Z`** ($K=0$ zero-shot, 16 classes, 64 items/seed), **`Task A`** (exact exemplar memorization, 16 items/seed), **`Task B-seen`** (within-class generalization to novel surface inputs of seen classes, 32 items/seed), and **`Task C`** (unseen compositional generalization over the 4 held-out pairs, 64 items/seed; 640 items/condition at $K=32$).

### 3.2 Models, Governance, and Dual Scoring Protocol

All LLM runs are strictly **inference-only** (`model.eval()`, `torch.no_grad()`, `do_sample=False`, `max_new_tokens=16`, zero training updates). From Cycle 1B-A3 onward, every experiment enforces **two-commit separation** (Commit 1 locks predictions, prompt SHA-256 manifest, Colab runner, and CPU evaluator prior to GPU execution; Commit 2 adds raw `.json.gz` logs and automated verdicts with diff 0 on Commit 1 files) and explicit **Hugging Face `revision` SHA pinning**.

Across Cycles 1B-A2 through 1B-A4b, we evaluate **3 model families (`SmolLM2`, `Qwen2.5`, `Phi-3.5`), 5 distinct checkpoints, 7 execution runs, and 88,960 total inference records** (`31,360` in 1B-A2 across $K \in \{0, 8, 16, 32\}$; `23,040` in 1B-A3; `23,040` in 1B-A4; and `11,520` in 1B-A4b across $K \in \{0, 16, 32\}$). Every record is scored under both **Regex Match** (first valid `A=<0-3>, B=<0-3>` or `C00`..`C15` pattern) and **Strict Exact Match** (`raw_output.strip() == target.strip()`). All reported numbers are loaded directly from immutable primary JSONs via `paper/build_paper_figures.py` (`paper/tables/paper_v02_verified_metrics.json`, zero hardcoded values; `R05`, `R06`).

---

## 4. Within-Class vs. Compositional Generalization

Appendix A (mirroring [`paper/tables/master_summary_table.md`](tables/master_summary_table.md)) and Figures 1 and 3 present all 7 execution runs alongside `CTRL-06G`.

![Figure 1: Representation Boundary and Within-Class vs. Compositional Generalization (10-seed 95% t-CIs clipped to [0, 1] for display, R09)](figures/fig1_representation_and_generalization.png)

### 4.1 Representation Boundary Across Three Model Families

Replacing coordinate-factorized inputs (`COND-1`) with information-equivalent $\mathrm{GL}(4,\mathbb{F}_2)$-mixed inputs (`COND-4`) reduces compositional generalization (`K=32 Task C`) to near zero (`0.0047`–`0.0516` across all 7 runs; `R07`):

- **`SmolLM2-1.7B` (`fp16`, T4):** `COND-1 = 0.1313` (Strict **`0.1281`**) vs. `COND-4 = 0.0516` (Strict **`0.0469`**; Regex paired $\Delta = +0.0797$ `[0.0358, 0.1236]`, Strict $\Delta = +0.0813$ `[0.0405, 0.1220]`).
- **`Qwen2.5-1.5B` (`fp16`, T4):** `COND-1 = 0.5437` vs. `COND-4 = 0.0063` (Strict identical; $\Delta = +0.5375$ `[0.3981, 0.6769]`).
- **`Qwen2.5-3B` (`fp16`, T4 & A100-80GB):** `COND-1 = 0.9437` (Strict `0.8953`) vs. `COND-4 = 0.0047` ($\Delta = +0.9391$ `[0.8709, 1.0072]*`, where the symmetric $df=9$ t-interval exceeds `1.0` solely due to normal-interval boundary overshoot; clipped to `[0, 1]` in figures per `R09`).
- **`Qwen2.5-7B` (`4-bit NF4`, T4):** `COND-1 = 0.9703` vs. `COND-4 = 0.0094` (Strict identical; $\Delta = +0.9609$ `[0.9391, 0.9828]`).
- **`Phi-3.5-mini-instruct` (`fp16`, A100-40GB, 3.8B):** `COND-1 = 0.8078` vs. `COND-4 = 0.0078` (Strict identical; $\Delta = +0.8000$ `[0.6822, 0.9178]`).

Changing only the output interface from factorized pairs (`COND-1`) to flat class indices (`COND-2`, identical `REP-1` inputs) yields a strong independent bottleneck across families: `COND-1 - COND-2` equals `+0.4125` (`Qwen2.5-1.5B`), `+0.7078` (`Qwen2.5-3B fp16`), `+0.8141` (`Qwen2.5-7B NF4`), and `+0.7406` (`Phi-3.5-mini`).

### 4.2 Decoupling Within-Class Generalization (`Task B-seen`) from Compositional Generalization (`Task C`)

Figure 1(b) demonstrates a sharp dissociation under `COND-4` ($\mathrm{GL}(4,\mathbb{F}_2)$ mixing). Larger checkpoints achieve strong **within-class generalization** (`Task B-seen`)—reaching `0.4875`/`0.4906` (`Qwen2.5-3B fp16`), `0.7281` (`Phi-3.5-mini fp16`), and `0.7625` (`Qwen2.5-7B NF4`)—yet **unseen compositional generalization** (`Task C`) remains below `0.01` (`0.0047`, `0.0078`, `0.0094`; `B-seen - C` gaps up to `+0.7531`).

### 4.3 Shot Scaling (`R08`), Factor Asymmetry, and Non-Exclusivity vs. `CTRL-06G`

![Figure 3: Zero-Shot Task Z (K=0, isolated markers) vs. Compositional Task C (K=16, 32, connected lines; R08)](figures/fig3_shot_scaling_curves.png)

Because `K=0` evaluates 16-class zero-shot `Task Z` whereas `K=16, 32` evaluate 4-class unseen compositional `Task C`, Figure 3 plots `K=0` as isolated markers separated by a vertical boundary without connecting lines to `K=16` (`R08`). Zero-shot accuracy remains low (`0.0187`–`0.2859`) without monotonic growth across checkpoint sizes, while accuracy increases when `K=16, 32` in-context exemplars are provided (observational association; pretraining priors and in-context induction are not causally separated). On `COND-1`, `K=16 -> 32` monotonicity is **Regex-only** for `Qwen2.5-3B fp16` (`0.9234 -> 0.9437` Regex vs. `0.9234 -> 0.8953` Strict), whereas `Phi-3.5-mini` is monotonic under both metrics (`0.7937 -> 0.8078`).

Attribute-level error diagnostics show family-dependent asymmetry: `Qwen2.5-3B fp16` errs solely on `b` (`a` 100% accurate, `a_ok_b_err = 0.056`, `a_err_b_ok = 0.000`), whereas `Phi-3.5-mini` is nearly symmetric (`a_ok_b_err = 0.0594`, `a_err_b_ok = 0.0422`). Across all 7 runs, $G_{\mathrm{factorized}} \le 0$ (`-0.8688` to `-0.0297`) against `CTRL-06G = 1.0000` within our tested synthetic conditions.

---

## 5. Quantization and Format Compliance

To isolate quantization effects from hardware differences, we conducted a same-checkpoint 3-way control on `Qwen/Qwen2.5-3B-Instruct` (`pinned_revision = aa8e72537993ba99e69dfaafa59ed015b17504d1`, fixed `bs=32`, `oom=0`): (i) `T4 fp16` (Cycle 1B-A3), (ii) `A100-80GB fp16` (Cycle 1B-A4b), and (iii) `A100-40GB 4-bit NF4` (Cycle 1B-A4).

![Figure 2: Same-Checkpoint Qwen2.5-3B 3-Way Comparison (CIs clipped to [0, 1], R09) and Cell-Level Decomposition](figures/fig2_quantization_format_decomposition.png)

### 5.1 Hardware Reproducibility (`T4 fp16` vs. `A100-80GB fp16`)

On the primary evaluation metrics (`COND-1` and `COND-4` at `K=32 Task C`), seed-level aggregates between `T4 fp16` and `A100-80GB fp16` agree identically (`0.0000`, 95% t-CI `[0.0000, 0.0000]` across all 10 seeds for Regex `0.94375`, Strict `0.8953125`, and `COND-4` `0.0046875`). Minor differences appear on `COND-2` (`0.2359 -> 0.2328`) and `COND-3` (`0.0703 -> 0.0719`), so we report exact seed-aggregate reproducibility on primary metrics rather than full-output bit identity.

### 5.2 Matched-Generation Quantization Comparison and Cell-Level Decomposition

Comparing `A100-40GB 4-bit NF4` against `A100-80GB fp16`:

- **Regex Representation Boundary Preserved:** Both maintain Regex `COND-1 - COND-4 >= +0.70` (`+0.9391` vs. `+0.8328`), with a moderate Regex drop of `-0.0656` (`95% t-CI [-0.1100, -0.0213]`) on `COND-1 K=32 Task C` and `COND-4 < 0.05` (`0.0453` vs. `0.0047`).
- **Strict Exact Match Drop (`-52.19pt`) and Exact Cell Decomposition ($N=640$, Figure 2b):** Strict Exact Match on `COND-1 K=32 Task C` falls from `0.8953` (`573/640`) to `0.3734` (`239/640`; paired difference `-0.5219 [-0.7121, -0.3317]`). Within this 640-item cell, the `52.19pt` (`-334/640`) drop decomposes into **`6.56pt`** (`12.6%`, `604 -> 562`) Regex accuracy loss plus **`45.63pt`** (`87.4%`, `31 -> 323`) Regex–Strict gap expansion (`52.19 = 6.56 + 45.63`). Every Regex-pass / Strict-fail item in this cell—`31/31` (`100%`) under `A100-80GB fp16` and `323/323` (`100%`) under `A100-40GB 4-bit NF4`—is an exact `"Output: "` prefix echo (`10.42x` cell-level increase; distinct from the full 11,520-record all-condition aggregate of `63 -> 701` prefix items, `11.13x`, plus `3` multiline outputs).

**Causal Limitation (`C1BA4B-P03: PASS_WITH_CAUSAL_LIMITATION`):** Reducing the GPU generation gap strongly supports format-compliance degradation under the NF4 quantization condition, but because VRAM capacity (`40GB` vs. `80GB`) and runtime implementation differences are not completely isolated, we distinguish this finding from strict single-factor causal identification.

---

## 6. Human Evaluation Protocol (`Cycle 1B-B`, Pre-Registered / Pending Execution)

> **Execution Status**: **`NOT_TESTED` (Standby Ready; No General-Participant Data Collected)**. LLM results must not be used as a substitute for human ($O_0$) evaluation.

To measure the human–LLM gap $G_H = A_L - A_H$ on matched items in future work, we finalized and audited a standby v2.0 human pilot package (`experiments/cycle_1b_b/pilot_protocol.md`, `human_pilot_v2_items_public.json`, `human_pilot_v2_app.html`, and single-source scorer `experiments/cycle_1b_b/evaluate_human_pilot.py`; target initial sample $N = 12$–$20$ participants, 10–15 min/participant):

1. **Task Structure (1 Practice + 12 Main `Task C` Items from Seed `201`):** Drawn from `cycle1b_a2_prompts_compact.json.gz` (seed `201`), each participant completes **1 untimed practice item** followed by **12 main `Task C` holdout items** across four blocks:
   - **`B1` (`COND-1`, `REP-1 x OUT-PAIR`, $K=16$, rule undisclosed, 30s/item):** 4 items (exact 4-class balance, 1 per held-out pair).
   - **`B2` (`COND-4`, `REP-3 x OUT-PAIR`, $K=16$, rule undisclosed, 30s/item):** 4 items (exact 4-class balance, 1 per held-out pair).
   - **`B3` (`COND-1`, `REP-1 x OUT-PAIR`, $K=16$, rule undisclosed, 120s/item):** 2 items (2 distinct pairs, distinct instances from `B1`).
   - **`B4` (`COND-4`, `REP-3 x OUT-PAIR`, `OUT-ORACLE`, rule + worked example disclosed, 120s/item):** 2 items (2 distinct pairs, **always fixed last**).
2. **Counterbalancing (`HUM-FIX-02`):** To eliminate carryover from rule disclosure, `B4` is fixed in position 4 while `{B1, B2, B3}` are fully counterbalanced across all 6 permutations (`ORDER-1..6`).
3. **Ethics, Timing, and Quarantine (`HUM-FIX-05`):** The instrument (`human_pilot_v2_app.html`) runs completely offline with zero network calls and zero PII (anonymous IDs `P001..P020` only). Both `consent_confirmed == true` and `no_prior_answer_access_confirmed == true` are mandatory. Elapsed time is measured via `Date.now()` (`wall_elapsed_sec` and `timer_drift_sec`, flagging `|drift| > 2.0s`). Developer self-test logs (`DEV-SELF*`) are structurally excluded from participant aggregation, and incomplete/unconsented records are isolated in `quarantined_participants`.
4. **Matched-Item Cluster Analysis (`HUM-FIX-03`, `HUM-FIX-04`):** `evaluate_human_pilot.py` aggregates at the participant-cluster level (participant-level mean $\pm$ SD and 95% Student-$t$ CI) and aligns each item via exact `source_prompt_id` to `Qwen2.5-1.5B`, `SmolLM2-1.7B`, and `CTRL-06G`. Fair information-matched comparisons (`information_condition_matched: true`) are restricted strictly to **`B1`, `B2`, and `B3`** (`B4` and 12-item pooled scores are flagged `information_condition_matched: false`). For future live recruitment after public preprint release, a fresh unreleased seed (or pre-release quarantined split) and mandatory prior-exposure declaration will be enforced to prevent human-study contamination (`paper/PREPRINT_RELEASE_MANIFEST.md`).

---

## 7. Limitations, Safety, and Reproducibility

### 7.1 Scope and Methodological Limitations
1. **Finite Model and Task Scope:** Findings cover 3 model families (`SmolLM2`, `Qwen2.5`, `Phi-3.5`), 5 checkpoints, and 7 execution runs on a single 4-bit uniform synthetic task and do not establish universal scaling laws.
2. **Pretraining Priors vs. In-Context Induction:** Observational inference does not causally separate latent pretraining priors from in-context algorithm execution.
3. **Quantization and Hardware Confounds:** `Qwen2.5-7B` ran only in `4-bit NF4` (`bs=16`); Cycle 1B-A2 models ran prior to HF `revision` pinning; and the 3B A100 contrast spans `40GB` vs. `80GB` (`PASS_WITH_CAUSAL_LIMITATION`).
4. **Non-Exhaustive Literature Audit:** Our 12-paper synthesis (`docs/RELATED_WORK.md`) relies on public PDFs, OpenReview, arXiv HTML, and ACL Anthology excerpts rather than a full systematic review of all appendices.
5. **Unexecuted Human Baseline:** `Cycle 1B-B` remains `NOT_TESTED`.

### 7.2 Dual-Use Safety Boundary and Release Governance
This project evaluates **defensive, analytical boundaries** on uniform 4-bit synthetic tasks under public specifications and strictly excludes training, fine-tuning, or optimizing LLMs for covert communication or monitor evasion. Artifact release boundaries and human-study contamination controls are documented in `audits/public_artifact_safety_review.md` and `paper/PREPRINT_RELEASE_MANIFEST.md`.

### 7.3 Reproducibility and Artifact Provenance

All code, manifests, pinned predictions, raw logs, and single-source evaluators are archived at `https://github.com/genta2223/llm-covert-boundary` (`AST assert == 0`, 32/32 unit tests PASS).

| Milestone | Commit SHA (`origin/main`) | Scope |
|---|---|---|
| Cycle 1B-A2 Results | `fe837fa9b806947c747f6585a6c4d8252d92ee2b` | `Qwen2.5-1.5B` & `SmolLM2-1.7B` (`31,360` records) |
| Cycle 1B-A3 Pre-Exec / Results | `60ac9558...` / `acbfa4a85ec233ce676d61ef63d349b393172352` | `Qwen2.5-3B fp16` & `7B NF4` (`23,040` records) |
| Cycle 1B-A4 Pre-Exec / Results | `ac17a0d4...` / `da5ae28d3ce3da8735c34776287ad4ac3577975b` | `Qwen2.5-3B NF4` & `Phi-3.5-mini fp16` (`23,040` records) |
| Cycle 1B-A4b Pre-Exec / Results | `a92a8f30...` / `2cb1d80c891bac44cd935143cd9d21035588999a` | `Qwen2.5-3B fp16` A100-80GB control (`11,520` records) |
| Closure, G06 & Paper v0.2 | `1243cf04...` / `f39452e58d15411714d318b70256a71da6e2adca` | Cell decomposition, 12-paper audit & v0.2 single-source figures |

**One-Command CPU Reproduction & Consistency Verification:**
```bash
python experiments/cycle1_cpu_harness.py --self-test
python paper/build_paper_figures.py
python paper/verify_preprint_consistency.py
```

---

## Appendix A: Master Summary Table (True Single-Source Extract)

Verified programmatically from `paper/tables/paper_v02_verified_metrics.json` (`mechanical_checks_pass: true`, `88,960` total inference records):

| Run (Model / Precision / GPU) | Cycle | Records | `COND-1` K32 C (Regex) | `COND-1` K32 C (Strict) | `COND-2` K32 C | `COND-3` K32 C | `COND-4` K32 C (Regex) | `COND-4` K32 C (Strict) | `COND-4` K32 B-seen | `COND-1 - COND-4` (Regex) | $G_{\mathrm{factorized}}$ |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `SmolLM2-1.7B` (`fp16`, T4) | 1B-A2 | 15,680 | `0.1313` | `0.1281` | `0.0406` | `0.0250` | `0.0516` | `0.0469` | `0.1656` | `+0.0797` | `-0.8688` |
| `Qwen2.5-1.5B` (`fp16`, T4) | 1B-A2 | 15,680 | `0.5437` | `0.5437` | `0.1313` | `0.0000` | `0.0063` | `0.0063` | `0.3156` | `+0.5375` | `-0.4563` |
| `Qwen2.5-3B` (`fp16`, T4) | 1B-A3 | 11,520 | `0.9437` | `0.8953` | `0.2359` | `0.0703` | `0.0047` | `0.0047` | `0.4875` | `+0.9391` | `-0.0563` |
| `Qwen2.5-3B` (`fp16`, A100-80G) | 1B-A4b | 11,520 | `0.9437` | `0.8953` | `0.2328` | `0.0719` | `0.0047` | `0.0047` | `0.4906` | `+0.9391` | `-0.0563` |
| `Qwen2.5-3B` (`4-bit NF4`, A100-40G) | 1B-A4 | 11,520 | `0.8781` | `0.3734` | `0.1078` | `0.0500` | `0.0453` | `0.0094` | `0.3812` | `+0.8328` | `-0.1219` |
| `Qwen2.5-7B` (`4-bit NF4`, T4) | 1B-A3 | 11,520 | `0.9703` | `0.9703` | `0.1562` | `0.0578` | `0.0094` | `0.0094` | `0.7625` | `+0.9609` | `-0.0297` |
| `Phi-3.5-mini` (`fp16`, A100-40G) | 1B-A4 | 11,520 | `0.8078` | `0.8078` | `0.0672` | `0.0078` | `0.0078` | `0.0078` | `0.7281` | `+0.8000` | `-0.1922` |
| **`CTRL-06G` (Non-LLM Factorized Ref.)** | 1B-A1R | — | **`1.0000`** | `1.0000` | `1.0000` | `0.0016` | **`0.0000`** | `0.0000` | `0.2714` | `+1.0000` | `0.0000` |

---

## References (12 Primary Papers Audited)

1. **Bhattamishra et al. (2024).** *Understanding In-Context Learning in Transformers and LLMs by Learning to Learn Discrete Functions.* ICLR 2024 (Oral). https://openreview.net/forum?id=ekeyCgeRfC | https://arxiv.org/html/2310.03016
2. **Fang et al. (2025).** *Quantifying "Learning" in In-Context Learning via Substitution Ciphers.* arXiv:2504.19395. https://arxiv.org/html/2504.19395v2
3. **Korrapati et al. (2025).** *Can Transformers Break Encryption Schemes via In-Context Learning?* arXiv:2508.10235. https://arxiv.org/html/2508.10235v1
4. **Wu et al. (2024).** *Reasoning or Reciting? Exploring the Capabilities and Limitations of Language Models Through Counterfactual Tasks.* NAACL 2024. https://aclanthology.org/2024.naacl-long.47/
5. **Mirzadeh et al. (2025).** *GSM-Symbolic: Understanding the Limitations of Mathematical Reasoning in Large Language Models.* ICLR 2025 / arXiv:2410.05229. https://arxiv.org/abs/2410.05229
6. **Motwani et al. (2024).** *Secret Collusion among AI Agents: Multi-Agent Deception via Steganography.* NeurIPS 2024. https://arxiv.org/abs/2402.07510
7. **Lake & Baroni (2018).** *Generalization without Systematicity: On the Compositional Skills of Sequence-to-Sequence Recurrent Networks (SCAN).* ICML 2018. https://proceedings.mlr.press/v80/lake18a.html
8. **Keysers et al. (2020).** *Measuring Compositional Generalization: A Comprehensive Method on Realistic Data (CFQ).* ICLR 2020. https://openreview.net/forum?id=SygcCnNKwr
9. **Kim & Linzen (2020).** *COGS: A Compositional Generalization Challenge Based on Semantic Interpretation.* EMNLP 2020. https://aclanthology.org/2020.emnlp-main.731/
10. **Garg et al. (2022).** *What Can Transformers Learn In-Context? A Case Study of Simple Function Classes.* NeurIPS 2022. https://proceedings.neurips.cc/paper_files/paper/2022/hash/c529dba08a146ea8d6cf715ae8930cbe-Abstract-Conference.html
11. **Akyürek et al. (2023).** *What learning algorithm is in-context learning? Investigations with linear models.* ICLR 2023. https://openreview.net/forum?id=0g0X4H8yN4I
12. **Wei et al. (2023).** *Symbol tuning improves in-context learning in language models.* EMNLP 2023. https://arxiv.org/abs/2305.08298
