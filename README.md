# Atlas Traffic-Flow Physics Primitives Falsification Suite (`atlas-traffic-flow-primitives`)

`SPDX-License-Identifier: LicenseRef-MITNC-1.0` · `certifies_zero_unknowns: false`

## Plain Overview

- **What breaks without it:** Copying highway traffic metaphors directly into LLM serving controllers, retry chains, or rollout search fails silently: memoryless LWR backpressure oscillates (`91.3%` throughput), single-stage highway dampers fail without physical no-passing conservation (`-15.1%` variance cut), sliding-window headway forgets earlier modes (`86.4%` of all-pairs), and applying diversity hashing to hub-dominated prefill cuts free kills (`12` vs `25`).
- **What it does:** Ships the pre-registered falsification suite (`PVFT-TRAFFIC-FLOW-PRIMITIVES-01`, `seed = 20261219`, `2026-12-19T23:43:01Z`) and targeted V2 remakes (`PVFT-TRAFFIC-REMAKE-V2-01`) in pure Python 3 stdlib (`traffic_flow_primitives.py`, `traffic_remake_v2.py`) with sealed JSON evidence under `evidence/`:
  - **V1 (`1 SURVIVED`, `3 FALSIFIED`):** Only **T4** (Braess Leave-One-Lane-Out gate) survived (`15/15` Wardrop traps caught, `0/15` FPR, `5/5` real attested Atlas GPU lanes). **T1** (memoryless LWR mirror), **T2** (Stern 1-in-12 damper), and **T3** (Daganzo window `k=3` headway) failed pre-registered kill gates with isolated failure shapes.
  - **V2 (`2 SURVIVED`, `1 FALSIFIED`, `1 NO-PREFILL CONFIRMED`):** **T2-V2** (1-bit local string-stability gain switch) hit `95.75%` solve rate (`+29.5 pp`, `-21.2%` steps vs best baseline). **T3-V2** ($O(1)$ VL/N-gram hash headway) matched $O(N^2)$ all-pairs (`100.0%` parity) at `8.65x` fewer ops on Decode/M81 while confirming diversity hashing must stay OFF on hub-dominated Prefill (`12` vs `25` free kills). **T1-V2** (crest-deadband sonar with linear `-1` backoff) beat fixed throughput `+31.2%` but missed the `-60%` p99 gate against `static_util_70pct` (`-58.0%`) and is parked in the Brine Pool.
- **How to use it:** Run `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` (`6/6` tests, `< 0.2 s`) and `sha256sum -c SHA256SUMS.txt` (`11/11` verified files; `12` tracked total including `SHA256SUMS.txt`) offline with zero third-party packages.

### Scope & What-Not Boundaries

- `certifies_zero_unknowns: false`. Passing a pre-registered gate bounds the tested failure mode only.
- Not a live GPU serving trace (`T1`, `T1-V2`, `T2`, `T2-V2`, `T3A`, and `T3-V2 Decode` are deterministic synthetic dynamical benchmarks).
- `T4` is a deterministic post-hoc ablation collar (`with_lane` vs `without_lane`), not a predictive heuristic.
- `T3-V2` $O(1)$ hash repulsion applies to Decode/M81 rollouts only; on hub-dominated Prefill probing it degrades free kills (`12` vs `25` for Static Hub Top-12).

### Opt-In Integration Hooks

All standalone code, tests, sealed evidence JSONs, and checksums run offline with zero vendor lock-in:

- **Standalone local verification:** Run `python3 -B -m unittest discover -s tests -p 'test_*.py' -v` (`6/6` tests) and `sha256sum -c SHA256SUMS.txt` (`11` verified files).
- **Optional native serving (`atlas-ingine`):** Users applying surviving ablation collars (`T4`), string-stability gain switching (`T2-V2`), or `O(1)` decode headway (`T3-V2`) alongside native local serving can inspect [`Atlas3DSS/atlas-ingine`](https://github.com/Atlas3DSS/atlas-ingine); standalone and optional.
- **Optional verification and omni-modal tools (`omni`):** Users evaluating exact `O(1)` Verified-Ledger / n-gram hash state (`T3-V2`) or modular decision/authorization primitives can inspect [`Atlas3DSS/atlas-verified-ledger`](https://github.com/Atlas3DSS/atlas-verified-ledger), [`Atlas3DSS/atlas-decision-966`](https://github.com/Atlas3DSS/atlas-decision-966), and [`Atlas3DSS/atlas-omni-wallet`](https://github.com/Atlas3DSS/atlas-omni-wallet); opt-in with zero forced workflow.
- **Sister Repositories:** [`Atlas3DSS/atlas-nogood-hypergraph`](https://github.com/Atlas3DSS/atlas-nogood-hypergraph) (`669`-nogood hypergraph corpus used by `T3B` / `T3-V2 Prefill`), [`Atlas3DSS/atlas-geomech-topo-primitives`](https://github.com/Atlas3DSS/atlas-geomech-topo-primitives), [`Atlas3DSS/atlas-stack-bench`](https://github.com/Atlas3DSS/atlas-stack-bench), and [`Atlas3DSS/unlv-masters-thesis`](https://github.com/Atlas3DSS/unlv-masters-thesis).

---

## Engineering Spec & Reproducibility

### Target System & Hardware

- **Runtime:** Python `>= 3.10` standard library only (verified on Linux `x86_64`, Python `3.12.3`).
- **Third-party PyPI dependencies:** None (`dependencies = []` in `pyproject.toml`).
- **Hardware:** Any CPU; no GPU required. Unit tests finish in `< 0.1 s`; full V1 or V2 runs finish in `~1.0 s`.
- **Optional sibling dependency:** Regenerating the real 669-nogood hypergraph benchmarks (`T3B`, `T3-V2 Prefill`, or CLI `main()`) requires sibling repository `../atlas-nogood-hypergraph` (`nogood_hypergraph_slip.py`) and the local nogood corpus. Standalone evaluations (`T1`, `T2`, `T4`, `T1-V2`, `T2-V2`) and all unit tests run without it.

### Data Provenance & Known Limitations

| Benchmark | Data Source | Exact Provenance & Known Limitations |
|---|---|---|
| **T1 / T1-V2** | Synthetic | 480-tick piecewise Greenshields/LWR diagram with shifting critical density `rho_c` (`8 -> 3 -> 6 -> 3`, 120 ticks each, multiplicative Gaussian jitter `sigma = 0.015`). Captures throughput-drop / latency-surge regime shifts; does not model real KV-cache allocator fragmentation or token-length distributions. `T1-V2` linear `-1` backoff reacts too slowly to abrupt `8 -> 3` drops (`-58.0%` vs `-60%` gate). |
| **T2** | Synthetic | 12-stage delayed-coupling Bando/IDM ring (`alpha = 0.68`, `tau = 2`, `T = 200`, step shift `1.0 -> 2.0` at `t = 100`). Software retry hops lack physical highway no-passing conservation, so 11 undamped hops regenerate full-amplitude waves. |
| **T2-V2** | Synthetic | 400 mixed episodes (200 contractive `g in [0.45, 0.68]`, 200 unstable `g in [1.05, 1.45]`, budget `10` steps, solve threshold `e <= 0.08`). Assumes scalar residual error `e_t` is observable after one local step. |
| **T3A / T3-V2 Decode** | Synthetic | 300 episodes of `N = 16` rollouts over `12` discrete modes with a `65%` dominant trap mode and uniform `35%/11` rare modes. Assumes exact discrete mode hashing (e.g., VL/N-gram signature). |
| **T3B / T3-V2 Prefill** | Real Atlas corpus | `669` thesis-clean nogoods mapped to `48` canonical stack primitives across `6` layers; exact CDCL unit-propagation cascade via `nogood_hypergraph_slip.py`. All `12` source file SHA-256 pins are recorded in `evidence/PREREGISTRATION.json`. |
| **T4A** | Analytical | `30` exact Wardrop-equilibrium Wheatstone routing networks (`15` Braess traps + `15` helpful parallel bypass lanes). |
| **T4B** | Real Atlas GPU ledger | `5` attested measured `(with_lane, without_lane)` pairs (`att-dca49af5`, `att-aa530324`, `att-cbf56a20`, `att-f1a39f7e`) recorded verbatim from sealed Atlas GPU evaluations. |

### Step-by-Step: Install & Reproduce

```bash
# 1. Clone the repository and verify Python >= 3.10
git clone https://github.com/Atlas3DSS/atlas-traffic-flow-primitives.git
cd atlas-traffic-flow-primitives
python3 --version

# 2. Optional editable install (zero PyPI dependencies)
python3 -m pip install --no-build-isolation --no-deps -e .

# 3. Run unit tests (verifies standalone V1/V2 logic and exact parity with sealed evidence)
python3 -B -m unittest discover -s tests -p 'test_*.py' -v

# 4. Verify cryptographic checksums across all tracked files
sha256sum -c SHA256SUMS.txt
```

To regenerate full V1 or V2 evidence JSONs including the `T3B` / `T3-V2` 669-nogood hypergraph runs (requires sibling `../atlas-nogood-hypergraph` and local nogood corpus):

```bash
python3 traffic_flow_primitives.py --repo-root <corpus-repo-root> --mtd-runs-root <mtd-runs-dir> --out-dir /tmp/v1_out --seed 20261219
python3 traffic_remake_v2.py --repo-root <corpus-repo-root> --mtd-runs-root <mtd-runs-dir> --out-dir /tmp/v2_out --seed 20261219
```

## Detailed Scorecards & Evidence Archive

<details>
<summary><strong>1. V1 4-Primitive Scorecard: PVFT-TRAFFIC-FLOW-PRIMITIVES-01 (1 SURVIVED, 3 FALSIFIED)</strong></summary>

| ID | Primitive (Upstream Physics) | Pre-Registered Kill Gate | Measured Result & Exact Failure Shape | Verdict |
|---|---|---|---|---|
| **T4** | **Braess Leave-One-Lane-Out (`LOLO`) Gate** (Braess 1968) | `100%` recall & `0%` FPR across 30 Wardrop networks + `5/5` on real Atlas GPU lanes | **`15/15` Wardrop Braess traps caught (`0/15` FPR)** + **`5/5` real attested Atlas lanes** (`Late_12_GDN`, `Mid_16L_DMA`, `Cold_Tile128_k1` flagged; `EARLY_12_GDN` & `DFlash-2` kept). Deterministic ablation collar, not a predictive heuristic. | **SURVIVED** |
| **T1** | **LWR Shockwave Rearview Mirror** ($\hat{c}=\Delta q/\Delta\rho \le 0$, Lighthill-Whitham-Richards 1955) | `>=95%` of best fixed throughput AND `>=30%` p99 latency cut under shifting $\rho_c$ | **Cut p99 latency `-75.7%` (`21.63` vs `89.00` static util cap / `122.20` `fixed_8`) and jam fraction `75.0% -> 10.4%`**, but **failed `>=95%` throughput gate (`51.92` vs `56.88 = 91.3%`)** because memoryless 1-step probing continuously oscillates around $\rho_c$ (`101` backpressure flips). Needs a deadband/probe-cooldown before deployment as a Monkey Beaming / Parliamentarian sonar trigger. | **FALSIFIED** |
| **T2** | **Stern 1-in-12 String-Stability Damper** (Bando 1995 / Stern 2018) | `1` damped stage cuts accordion variance `>=50%` AND beats global all-12 clamping on step tracking | **Hard failure (`-15.1%` variance cut: `5.175` vs `6.099`, `max_amp = 5.0`; tracking MAE `2.314` vs global clamp `0.870`).** Unlike asphalt highways with physical no-passing conservation, 11 unconstrained software hops at $\alpha\tau = 1.36 \gg 0.5$ regenerate full-amplitude waves before returning to stage 6. | **FALSIFIED** |
| **T3** | **Daganzo $O(N)$ Forward-Headway Anti-Bunching** (Newell-Potts 1964 / Daganzo 2009) | `>=+15%` over `i.i.d.` on BOTH multimodal `T3A` & real hypergraph `T3B` AND `>=90%` of $O(N^2)$ all-pairs | **T3A (65%-trap M81 rollouts):** crushed `i.i.d.` (`+61.5%` unique modes `8.82 vs 5.46`, `pass@16: 40.3% -> 77.3%`) at `4.2×` fewer comparisons, but hit **`86.4%` of $O(N^2)$ all-pairs** (`< 90%` gate; window `k=3` forgets earlier modes). **T3B (669-nogood batch-12):** beat `i.i.d.` (`22 vs 12.06 = +82.4%`) and hit `95.7%` of all-pairs (`23`) at `3.0×` fewer comparisons, yet **Static Hub Top-12 (`25`) beat both diversity methods** on hub-dominated CDCL probing. | **FALSIFIED** |

Full raw numbers are stored in `evidence/traffic_flow_primitives_results.json`:

- **T1 policies:** `fixed_2` (`q=37.528`, `p50=12.178`, `p99=13.058`, `jam=0.0`), `fixed_4` (`q=56.484`, `p50=20.521`, `p99=22.004`, `jam=0.5`), `fixed_8` (`q=53.553`, `p50=113.965`, `p99=122.196`, `jam=0.75`), `static_util_70pct` (`q=56.878`, `p50=83.008`, `p99=89.004`, `jam=0.75`), `t1_lwr_mirror` (`q=51.917`, `p50=12.684`, `p99=21.626`, `jam=0.1042`, `backpressure_events=101`).
- **T2 modes:** `undamped` (`var=6.098621`, `max_amp=5.0`, `mae=2.37301`), `global_clamp_all12` (`var=0.00014`, `max_amp=0.0492`, `mae=0.86992`), `t2_stern_1in12` (`var=5.175457`, `max_amp=5.0`, `mae=2.31385`).
- **T3A (M81):** `iid` (`5.46` modes, `40.33%` pass@16), `daganzo_oN_w3` (`8.817` modes, `77.33%` pass@16, `27,696` comps), `allpairs_oN2` (`10.2` modes, `88.33%` pass@16, `116,343` comps).
- **T3B (669-nogood batch-12):** `iid` (`12.06` free kills), `daganzo_oN` (`22` kills, `877` comps), `allpairs_oN2` (`23` kills, `2,662` comps), `static_hub_top12` (`25` kills).

</details>

<details>
<summary><strong>2. V2 Targeted Remakes: PVFT-TRAFFIC-REMAKE-V2-01 (2 SURVIVED, 1 FALSIFIED, 1 NO-PREFILL CONFIRMED)</strong></summary>

| ID | Remake | Measured Result | Verdict |
|---|---|---|---|
| **T2-V2** | **Local String-Stability Gain Switch** ($\hat{g} < 0.95 \to \text{M80}$, $\hat{g} \ge 0.95 \to \text{M81}$) | **`95.75%` solve rate** (`100%` good well, `91.5%` unstable well) in **`5.55` mean steps** vs best baseline `fixed_half` (`66.25%`, `7.04` steps -> **`+29.5 pp` & `-21.2%` fewer steps**). | **SURVIVED** |
| **T3-V2** | **$O(1)$ VL / N-Gram Hash Headway** (`Decode / M81` vs `Prefill`) | **Decode/M81:** **`10.20` modes & `88.33% pass@16` (`100.0%` parity with $O(N^2)$ all-pairs)** at **`8.65×` fewer ops** (`13,455` vs `116,343`). **Prefill:** confirmed **OFF** (`Hub Top-12 = 25` vs `layer hash diversity = 12`). | **SURVIVED (`Decode/VL`) / NO-PREFILL** |
| **T1-V2** | **LWR Crest-Deadband Sonar (`-1` backoff)** | Crushed throughput **`+31.2%` (`74.61` vs `56.88`)**, p50 (`14.0` vs `83.0`), jams (`7.7%` vs `75%`), and p99 vs `fixed_8` (`-69.4%`), but linear `-1` step-down during abrupt `8 -> 3` drops left p99 cut vs `static_util` at `-58.0%` (`2.0 pp` short of `-60%` gate). Parked in Brine Pool pending AIMD multiplicative backoff (`rho //= 2`). | **FALSIFIED (Brine Pool)** |

Full raw numbers are stored in `evidence/traffic_remake_v2_results.json`:

- **T1-V2 policies:** `fixed_4` (`q=56.484`, `p50=20.521`, `p99=22.004`, `jam=0.5`), `fixed_8` (`q=53.553`, `p50=113.965`, `p99=122.196`, `jam=0.75`), `static_util_70pct` (`q=56.878`, `p50=83.008`, `p99=89.004`, `jam=0.75`), `t1_v2_lwr_deadband` (`q=74.607`, `p50=14.003`, `p99=37.386`, `jam=0.0771`, `backpressure_events=40`).
- **T2-V2 policies:** `always_m80` (`50.0%` overall, `100.0%` good, `0.0%` unstable, `7.263` steps), `always_m81` (`65.25%` overall, `62.0%` good, `68.5%` unstable, `6.43` steps), `fixed_alt_m81_m80` (`43.75%` overall, `43.5%` good, `44.0%` unstable, `7.657` steps), `fixed_half_m80_then_m81` (`66.25%` overall, `88.5%` good, `44.0%` unstable, `7.04` steps), `t2_v2_gain_switch` (`95.75%` overall, `100.0%` good, `91.5%` unstable, `5.548` steps).
- **T3-V2 Decode/M81:** `iid` (`5.46` modes, `40.33%` pass@16), `window_k3` (`8.817` modes, `77.33%` pass@16), `allpairs_oN2` (`10.2` modes, `88.33%` pass@16, `116,343` ops), `vl_o1_hash` (`10.2` modes, `88.33%` pass@16, `13,455` ops, `8.65×` ops speedup).
- **T3-V2 Prefill:** `hub_top12_free_kills = 25` vs `layer_hash_diversity_free_kills = 12`.

</details>

<details>
<summary><strong>3. T4B Real Attested Atlas GPU Ablation Pairs &amp; Repository Manifest</strong></summary>

| Attested Lane | With Lane | Without Lane | Metric Direction | Ground Truth Braess Trap | LOLO Flagged |
|---|---:|---:|---|---|---|
| `Late_12_GDN_on_Qwen35_4B_PackedK16_NLL (att-dca49af5)` | `0.3875` | `0.3848` | Lower is better | `True` | `True` |
| `Mid_16_Layers_HotSwap_DMA_on_Multilingual_BPB (att-aa530324)` | `1.2400` | `1.2206` | Lower is better | `True` | `True` |
| `Cold_Tile128_k1_Neuron_Column_on_Qwen35_4B_BPB (att-cbf56a20)` | `1.2069` | `1.2060` | Lower is better | `True` | `True` |
| `EARLY_12_GDN_Recurrent_State_on_PackedK16_Acc (att-dca49af5)` | `1.0000` | `0.1250` | Higher is better | `False` | `False` |
| `DFlash2_Speculative_Drafter_on_Inkling2_Sm70_TokS (att-f1a39f7e)` | `119.95` | `85.17` | Higher is better | `False` | `False` |

**Repository files:**

- `traffic_flow_primitives.py`: V1 falsification suite (`T1` to `T4`).
- `traffic_remake_v2.py`: V2 targeted remake suite (`T1-V2`, `T2-V2`, `T3-V2`).
- `tests/test_traffic_flow_primitives.py`: Unit tests and sealed-evidence parity checks.
- `evidence/PREREGISTRATION.json`: Pre-registration record with 12 corpus SHA-256 source pins.
- `evidence/traffic_flow_primitives_results.json`: Sealed V1 scorecard and raw metrics.
- `evidence/traffic_remake_v2_results.json`: Sealed V2 scorecard and raw metrics.
- `pyproject.toml`, `requirements.txt`, `.gitignore`: Packaging and reproducibility metadata.
- `SHA256SUMS.txt`: SHA-256 manifest covering all `11` verified files (`12` tracked total including `SHA256SUMS.txt`).
- `LICENSE`: `LicenseRef-MITNC-1.0`.

</details>
