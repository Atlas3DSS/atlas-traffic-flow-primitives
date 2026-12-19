# Atlas Traffic-Flow Physics Primitives Falsification Suite (`atlas-traffic-flow-primitives`)

`SPDX-License-Identifier: LicenseRef-MITNC-1.0` · `certifies_zero_unknowns: false`

Pre-registered, M28-honest falsification gauntlet (`PVFT-TRAFFIC-FLOW-PRIMITIVES-01`) testing **4 traffic-flow physics primitives** (`LWR` shockwave rearview mirror, `Bando/Stern` 1-in-12 string damper, `Newell-Potts/Daganzo` $O(N)$ headway anti-bunching, and `Braess` leave-one-lane-out gate) against strong baselines on shifting throughput-density regimes, 12-stage noisy chains, skewed multimodal search, and real Atlas data (`669` thesis-clean nogoods + attested GPU ablations).

## 1. Exact 4-Primitive Scorecard (**1 SURVIVED · 3 FALSIFIED**)

| ID | Primitive (Upstream Physics) | Pre-Registered Kill Gate | Measured Result & Exact Failure Shape | Verdict |
|---|---|---|---|---|
| **T4** | **Braess Leave-One-Lane-Out (`LOLO`) Gate** (Braess 1968) | `100%` recall & `0%` FPR across 30 Wardrop networks + `5/5` on real Atlas GPU lanes | **`15/15` Wardrop Braess traps caught (`0/15` FPR)** + **`5/5` real attested Atlas lanes** (`Late_12_GDN`, `Mid_16L_DMA`, `Cold_Tile128_k1` flagged; `EARLY_12_GDN` & `DFlash-2` kept). Deterministic ablation collar, not a predictive heuristic. | **SURVIVED** |
| **T1** | **LWR Shockwave Rearview Mirror** ($\hat{c}=\Delta q/\Delta\rho \le 0$, Lighthill–Whitham–Richards 1955) | `>=95%` of best fixed throughput AND `>=30%` p99 latency cut under shifting $\rho_c$ | **Cut p99 latency `-75.7%` (`21.63` vs `89.00` static util cap / `122.20` `fixed_8`) and jam fraction `75.0% -> 10.4%`**, but **failed `>=95%` throughput gate (`51.92` vs `56.88 = 91.3%`)** because memoryless 1-step probing continuously oscillates around $\rho_c$ (`101` backpressure flips). Needs a deadband/probe-cooldown before deployment as a Monkey Beaming / Parliamentarian sonar trigger. | **FALSIFIED** |
| **T2** | **Stern 1-in-12 String-Stability Damper** (Bando 1995 / Stern 2018) | `1` damped stage cuts accordion variance `>=50%` AND beats global all-12 clamping on step tracking | **Hard failure (`-15.1%` variance cut: `5.175` vs `6.099`, `max_amp = 5.0`; tracking MAE `2.314` vs global clamp `0.870`).** Unlike asphalt highways with physical no-passing conservation, 11 unconstrained software hops at $\alpha\tau = 1.36 \gg 0.5$ regenerate full-amplitude waves before returning to stage 6. | **FALSIFIED** |
| **T3** | **Daganzo $O(N)$ Forward-Headway Anti-Bunching** (Newell–Potts 1964 / Daganzo 2009) | `>=+15%` over `i.i.d.` on BOTH multimodal `T3A` & real hypergraph `T3B` AND `>=90%` of $O(N^2)$ all-pairs | **T3A (65%-trap M81 rollouts):** crushed `i.i.d.` (`+61.5%` unique modes `8.82 vs 5.46`, `pass@16: 40.3% -> 77.3%`) at `4.2×` fewer comparisons, but hit **`86.4%` of $O(N^2)$ all-pairs** (`< 90%` gate; window `k=3` forgets earlier modes). **T3B (669-nogood batch-12):** beat `i.i.d.` (`22 vs 12.06 = +82.4%`) and hit `95.7%` of all-pairs (`23`) at `3.0×` fewer comparisons, yet **Static Hub Top-12 (`25`) beat both diversity methods** on hub-dominated CDCL probing. | **FALSIFIED** |

## 2. Reproduce & Verify Locally

```bash
python3 -B -m unittest discover -s tests -p 'test_*.py' -v
sha256sum -c SHA256SUMS.txt
```

## 3. Targeted V2 Remakes (`PVFT-TRAFFIC-REMAKE-V2-01`: **2 SURVIVED · 1 FALSIFIED · 1 NO-PREFILL CONFIRMED**)

| ID | Remake | Measured Result | Verdict |
|---|---|---|---|
| **T2-V2** | **Local String-Stability Gain Switch** ($\hat{g} < 0.95 \to \text{M80}$, $\hat{g} \ge 0.95 \to \text{M81}$) | **`95.75%` solve rate** (`100%` good well, `91.5%` unstable well) in **`5.55` mean steps** vs best baseline `fixed_half` (`66.25%`, `7.04` steps -> **`+29.5 pp` & `-21.2%` fewer steps**). | **SURVIVED** |
| **T3-V2** | **$O(1)$ VL / N-Gram Hash Headway** (`Decode / M81` vs `Prefill`) | **Decode/M81:** **`10.20` modes & `88.33% pass@16` (`100.0%` parity with $O(N^2)$ all-pairs)** at **`8.65×` fewer ops** (`13,455` vs `116,343`). **Prefill:** confirmed **OFF** (`Hub Top-12 = 25` vs `layer hash diversity = 12`). | **SURVIVED (`Decode/VL`) / NO-PREFILL** |
| **T1-V2** | **LWR Crest-Deadband Sonar (`-1` backoff)** | Crushed throughput **`+31.2%` (`74.61` vs `56.88`)**, p50 (`14.0` vs `83.0`), jams (`7.7%` vs `75%`), and p99 vs `fixed_8` (`-69.4%`), but linear `-1` step-down during abrupt `8 -> 3` drops left p99 cut vs `static_util` at `-58.0%` (`2.0 pp` short of `-60%` gate). Parked in Brine Pool pending AIMD multiplicative backoff (`rho //= 2`). | **FALSIFIED (Brine Pool)** |
