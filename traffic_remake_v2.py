#!/usr/bin/env python3
"""
PVFT-TRAFFIC-REMAKE-V2-01
Tests the 3 targeted remakes derived directly from PVFT-TRAFFIC-FLOW-PRIMITIVES-01 failure shapes:
  T1-V2: LWR Shockwave Mirror WITH Crest Deadband & Probe Cooldown (CPU Sonar for Monkey Beaming / Parliamentarian)
  T2-V2: Local String-Stability Gain Switch (g_hat < 1 -> M80 Walk Down Well; g_hat >= 1 -> M81 Jump Out)
  T3-V2: O(1) VL/N-Gram Hash Headway across Decode/M81 (expect SURVIVE) vs Prefill (expect FALSIFIED/NO-PREFILL)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import pathlib
import random
import statistics
import sys
import time
from typing import Any, Dict, List, Sequence, Set, Tuple

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "atlas-nogood-hypergraph"))
import nogood_hypergraph_slip as nh


def sha256_file(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


# ===========================================================================
# T1-V2: LWR Shockwave Mirror WITH Crest Deadband & Probe Cooldown
# ===========================================================================
def eval_t1_v2_lwr_with_deadband(seed: int = 20261219) -> Dict[str, Any]:
    phases = [(120, 8.0), (120, 3.0), (120, 6.0), (120, 3.0)]
    rho_c_schedule: List[float] = []
    for dur, rc in phases:
        rho_c_schedule.extend([rc] * dur)

    def fundamental_diagram(rho: float, rho_c: float, noise_rng: random.Random) -> Tuple[float, float]:
        q_peak = 100.0 * (rho_c / 8.0) ** 0.45
        if rho <= rho_c:
            frac = rho / rho_c
            q = q_peak * (1.15 * frac - 0.15 * frac * frac)
            lat = 10.0 + 4.0 * frac
        else:
            excess = (rho - rho_c) / max(1.0, rho_c)
            q = max(5.0, q_peak * (1.0 - 0.42 * excess))
            lat = 14.0 + 45.0 * (excess ** 1.65)
        jitter = 1.0 + noise_rng.gauss(0.0, 0.015)
        return max(1.0, q * jitter), max(1.0, lat * jitter)

    def run_policy(name: str) -> Dict[str, Any]:
        lrng = random.Random(seed + 1001)
        rho = 2.0
        prev_rho = 1.0
        prev_q = 0.0
        parked_q = 0.0
        cooldown = 0
        qs: List[float] = []
        lats: List[float] = []
        jam_ticks = 0
        bp_events = 0

        for t, rc in enumerate(rho_c_schedule):
            if name == "fixed_4":
                rho = 4.0
            elif name == "fixed_8":
                rho = 8.0
            elif name == "static_util_70pct":
                rho = 7.0
            elif name == "t1_v2_lwr_deadband":
                pass

            q, lat = fundamental_diagram(rho, rc, lrng)
            qs.append(q)
            lats.append(lat)
            if rho > rc:
                jam_ticks += 1

            if name == "t1_v2_lwr_deadband":
                if t == 0:
                    prev_rho, prev_q, parked_q = rho, q, q
                    rho = min(10.0, rho + 1.0)
                elif cooldown > 0:
                    # Stay parked cleanly on the crest unless sudden regime shift drops q by >8% or lat > 18!
                    if (q < 0.92 * parked_q) or (lat > 18.0):
                        bp_events += 1
                        cooldown = 0
                        prev_rho, prev_q = rho, q
                        rho = max(1.0, rho - 1.0)
                    else:
                        cooldown -= 1
                        if cooldown == 0:
                            # Gentle 1-lane upward sonar ping to detect if rho_c widened!
                            prev_rho, prev_q, parked_q = rho, q, q
                            rho = min(10.0, rho + 1.0)
                else:
                    drho = rho - prev_rho
                    dq = q - prev_q
                    if abs(drho) > 1e-6:
                        c_hat = dq / drho
                        if drho > 0:
                            if c_hat > 2.5 and lat <= 16.0:
                                # Still climbing cleanly on free-flow branch -> open another lane!
                                prev_rho, prev_q, parked_q = rho, q, q
                                rho = min(10.0, rho + 1.0)
                            else:
                                # Hit crest or jammed branch (c_hat <= 0) -> step back 1 lane & LOCK CREST DEADBAND!
                                bp_events += 1
                                prev_rho, prev_q = rho, q
                                rho = max(1.0, rho - 1.0)
                                parked_q = prev_q
                                cooldown = 14
                        else:
                            # Stepping down from jam: if throughput ROSE while reducing lanes (c_hat < 0), keep stepping down!
                            if c_hat < -1.0 or lat > 17.0:
                                bp_events += 1
                                prev_rho, prev_q = rho, q
                                rho = max(1.0, rho - 1.0)
                            else:
                                # Exited jam cleanly -> park on crest!
                                parked_q = q
                                cooldown = 14

        ls = sorted(lats)
        return {
            "mean_throughput": round(statistics.mean(qs), 3),
            "p50_latency": round(ls[len(ls) // 2], 3),
            "p99_latency": round(ls[min(len(ls) - 1, int(0.99 * len(ls)))], 3),
            "jam_fraction": round(jam_ticks / len(rho_c_schedule), 4),
            "backpressure_events": bp_events,
        }

    pols = {p: run_policy(p) for p in ("fixed_4", "fixed_8", "static_util_70pct", "t1_v2_lwr_deadband")}
    best_fixed_q = max(pols[p]["mean_throughput"] for p in ("fixed_4", "fixed_8", "static_util_70pct"))
    t1 = pols["t1_v2_lwr_deadband"]
    q_ratio = t1["mean_throughput"] / max(1e-9, best_fixed_q)
    p99_red_util = 1.0 - (t1["p99_latency"] / max(1e-9, pols["static_util_70pct"]["p99_latency"]))
    p99_red_f8 = 1.0 - (t1["p99_latency"] / max(1e-9, pols["fixed_8"]["p99_latency"]))
    passed = (q_ratio >= 0.96) and (p99_red_util >= 0.60) and (p99_red_f8 >= 0.60)
    return {
        "primitive": "T1_V2_LWR_SONAR_WITH_CREST_DEADBAND",
        "kill_gate": ">=96% of best fixed throughput AND >=60% p99 cut vs static util & fixed_8 across shifting rho_c",
        "verdict": "SURVIVED" if passed else "FALSIFIED",
        "throughput_ratio_vs_best_fixed": round(q_ratio, 4),
        "p99_reduction_vs_static_util": round(p99_red_util, 4),
        "p99_reduction_vs_fixed_8": round(p99_red_f8, 4),
        "policies": pols,
    }


# ===========================================================================
# T2-V2: String-Stability Gain Switch (g_hat < 1 -> M80; g_hat >= 1 -> M81)
# ===========================================================================
def eval_t2_v2_well_switch(seed: int = 20261219) -> Dict[str, Any]:
    """
    Tests the 1-bit 'walk down the well (M80) vs jump out (M81)' controller across
    400 mixed landscapes (200 contractive basins where M80 steps contract residual error
    e_{t+1} = g * e_t with g in [0.45, 0.72] + 200 string-unstable / repelling wells where
    local steps amplify or oscillate g in [1.05, 1.45] until you jump out via M81 to a
    contractive basin!). Budget = 10 steps, solve threshold e <= 0.08.
    Compares: Always-M80, Always-M81 (random restart every step), Fixed-50/50 split,
    and T2-V2 Online Gain Switch (measures g_hat = e_t / e_{t-1} after 1 local step:
    if g_hat < 0.95 -> keep walking down M80; if g_hat >= 0.95 -> jump OUT via M81!).
    Kill Gate: T2-V2 must beat Always-M80, Always-M81, AND Fixed-50/50 on BOTH overall
    solve rate (>= +5.0 pp over best baseline) AND lower mean steps-to-solve!
    """
    rng = random.Random(seed + 222)
    n_ep = 400
    budget = 10
    solve_eps = 0.08

    # Generate 400 reproducible mixed episodes (50% start in good well, 50% start in unstable well)
    episodes = []
    for i in range(n_ep):
        in_good_well = (i % 2 == 0)
        g_init = rng.uniform(0.45, 0.68) if in_good_well else rng.uniform(1.05, 1.45)
        e0 = rng.uniform(0.55, 0.95)
        # M81 jump landings: 40% chance of landing in a contractive well (g in [0.45, 0.68], e in [0.45, 0.85])
        # and 10% chance of instant direct hit (e <= 0.07)
        jumps = []
        for _ in range(budget + 2):
            u = rng.random()
            if u < 0.10:
                jumps.append((True, 0.5, 0.05))
            elif u < 0.55:
                jumps.append((True, rng.uniform(0.45, 0.68), rng.uniform(0.45, 0.85)))
            else:
                jumps.append((False, rng.uniform(1.05, 1.45), rng.uniform(0.55, 0.95)))
        episodes.append((in_good_well, g_init, e0, jumps))

    def eval_pol(pol: str) -> Dict[str, Any]:
        solved_tot = 0
        solved_good = 0
        solved_bad = 0
        steps_list = []

        for in_good, g0, e0, jumps in episodes:
            g = g0
            e = e0
            prev_e = None
            j_idx = 0
            solved = False
            steps_used = budget

            for step in range(1, budget + 1):
                if e <= solve_eps:
                    solved = True
                    steps_used = step - 1
                    break
                if pol == "always_m80":
                    action = "m80"
                elif pol == "always_m81":
                    action = "m81"
                elif pol == "fixed_half_m80_then_m81":
                    action = "m80" if step <= (budget // 2) else "m81"
                elif pol == "fixed_alt_m81_m80":
                    action = "m81" if (step % 2 == 1) else "m80"
                elif pol == "t2_v2_gain_switch":
                    if prev_e is None:
                        action = "m80"  # 1 probe step to measure local string-stability gain g_hat!
                    else:
                        g_hat = e / max(1e-9, prev_e)
                        action = "m80" if g_hat < 0.95 else "m81"
                else:
                    raise ValueError(pol)

                if action == "m80":
                    prev_e = e
                    e = min(3.0, e * g)
                else:
                    # M81 jump out of current well!
                    _, g, e = jumps[j_idx]
                    j_idx += 1
                    prev_e = None  # fresh basin: measure g_hat on next step!

                if e <= solve_eps:
                    solved = True
                    steps_used = step
                    break

            solved_tot += int(solved)
            if in_good:
                solved_good += int(solved)
            else:
                solved_bad += int(solved)
            steps_list.append(steps_used)

        return {
            "overall_solve_rate": round(solved_tot / n_ep, 4),
            "good_well_solve_rate": round(solved_good / (n_ep // 2), 4),
            "unstable_well_solve_rate": round(solved_bad / (n_ep // 2), 4),
            "mean_steps": round(statistics.mean(steps_list), 3),
        }

    pols = {
        p: eval_pol(p)
        for p in ("always_m80", "always_m81", "fixed_half_m80_then_m81", "fixed_alt_m81_m80", "t2_v2_gain_switch")
    }
    baselines = ("always_m80", "always_m81", "fixed_half_m80_then_m81", "fixed_alt_m81_m80")
    best_base_name = max(baselines, key=lambda k: pols[k]["overall_solve_rate"])
    best_base = pols[best_base_name]
    sw = pols["t2_v2_gain_switch"]
    delta_pp = round(100.0 * (sw["overall_solve_rate"] - best_base["overall_solve_rate"]), 2)
    faster = sw["mean_steps"] < best_base["mean_steps"]
    passed = (delta_pp >= 5.0) and faster
    return {
        "primitive": "T2_V2_STRING_GAIN_WELL_SWITCH",
        "kill_gate": "Beat best baseline (Always-M80/M81/Fixed-Splits) by >= +5.0 pp overall solve rate AND strictly fewer mean steps",
        "verdict": "SURVIVED" if passed else "FALSIFIED",
        "best_baseline": best_base_name,
        "delta_solve_pp_vs_best_baseline": delta_pp,
        "fewer_mean_steps_vs_best_baseline": faster,
        "policies": pols,
    }


# ===========================================================================
# T3-V2: O(1) VL/N-Gram Hash Headway (Decode/M81 vs Prefill 3-Surface Split)
# ===========================================================================
def eval_t3_v2_vl_hash_3surface(
    n_nodes: int,
    nodes: Sequence[str],
    node_to_layer: Dict[str, str],
    edges: Sequence[Tuple[int, ...]],
    seed: int = 20261219,
) -> Dict[str, Any]:
    # Surface 1: Decode / M81 Parallel Rollout with O(1) VL/N-Gram Hash Set vs Sliding Window k=3 vs O(N^2) All-Pairs
    k_modes = 12
    n_roll = 16
    mode_probs = [0.65] + [0.35 / (k_modes - 1)] * (k_modes - 1)

    def sample_mode(lrng: random.Random) -> int:
        u = lrng.random()
        c = 0.0
        for mi, p in enumerate(mode_probs):
            c += p
            if u <= c:
                return mi
        return k_modes - 1

    pol_names = ("iid", "daganzo_window_k3", "allpairs_oN2", "t3_v2_vl_o1_hash")
    uniq = {p: [] for p in pol_names}
    pass16 = {p: [] for p in pol_names}
    ops = {p: 0 for p in pol_names}

    for ep in range(300):
        target = 1 + (ep % (k_modes - 1))
        for pol in pol_names:
            lrng = random.Random(seed + 3100 + ep)
            chosen: List[int] = []
            seen_hash: Set[int] = set()
            for _ in range(n_roll):
                cand = sample_mode(lrng)
                if pol == "daganzo_window_k3" and chosen:
                    for _r in range(4):
                        win = chosen[-3:]
                        ops[pol] += len(win)
                        if cand not in win:
                            break
                        cand = sample_mode(lrng)
                elif pol == "allpairs_oN2" and chosen:
                    for _r in range(4):
                        ops[pol] += len(chosen)
                        if cand not in chosen:
                            break
                        cand = sample_mode(lrng)
                elif pol == "t3_v2_vl_o1_hash" and seen_hash:
                    for _r in range(4):
                        ops[pol] += 1  # O(1) exact hash-table lookup!
                        if cand not in seen_hash:
                            break
                        cand = sample_mode(lrng)
                chosen.append(cand)
                seen_hash.add(cand)
            uniq[pol].append(len(set(chosen)))
            pass16[pol].append(int(target in chosen))

    # Surface 2: Prefill / Hub-Dominated 669-Nogood Batch-12 (Explicitly confirm diversity loses to Hub/Corona!)
    v_to_e = [set() for _ in range(n_nodes)]
    for ei, e in enumerate(edges):
        for v in e:
            v_to_e[v].add(ei)
    active = [v for v in range(n_nodes) if v_to_e[v]]
    deg_order = sorted(active, key=lambda v: (-len(v_to_e[v]), v))
    hub_kills = nh.simulate_cdcl_unit_prop_cascade(n_nodes, nodes, node_to_layer, edges, deg_order[:12])["n_free_kills"]

    # Layer-dedup hash (O(1) per-layer anti-clumping on prefill: 2 per layer across 6 layers)
    by_layer: Dict[str, List[int]] = {}
    for v in deg_order:
        by_layer.setdefault(node_to_layer[nodes[v]], []).append(v)
    hash_prefill_batch: List[int] = []
    for round_i in range(2):
        for l_name in sorted(by_layer.keys()):
            if round_i < len(by_layer[l_name]):
                hash_prefill_batch.append(by_layer[l_name][round_i])
    hash_prefill_kills = nh.simulate_cdcl_unit_prop_cascade(n_nodes, nodes, node_to_layer, edges, hash_prefill_batch)["n_free_kills"]

    u_vl = statistics.mean(uniq["t3_v2_vl_o1_hash"])
    u_ap = statistics.mean(uniq["allpairs_oN2"])
    p_vl = statistics.mean(pass16["t3_v2_vl_o1_hash"])
    p_ap = statistics.mean(pass16["allpairs_oN2"])
    speedup_ops = ops["allpairs_oN2"] / max(1, ops["t3_v2_vl_o1_hash"])
    decode_pass = (u_vl / u_ap >= 0.99) and (p_vl / p_ap >= 0.99) and (speedup_ops >= 5.0)
    prefill_no_confirmed = hash_prefill_kills < hub_kills

    return {
        "primitive": "T3_V2_VL_O1_HASH_3SURFACE",
        "kill_gate": "Decode/M81: >=99% of O(N^2) unique modes & pass@16 at >=5x fewer ops; Prefill: confirm diversity hash < Hub targeting",
        "decode_vl_verdict": "SURVIVED" if decode_pass else "FALSIFIED",
        "prefill_no_confirmed": prefill_no_confirmed,
        "decode_m81": {
            "iid_unique_modes": round(statistics.mean(uniq["iid"]), 3),
            "iid_pass16": round(statistics.mean(pass16["iid"]), 4),
            "window_k3_unique_modes": round(statistics.mean(uniq["daganzo_window_k3"]), 3),
            "window_k3_pass16": round(statistics.mean(pass16["daganzo_window_k3"]), 4),
            "allpairs_oN2_unique_modes": round(u_ap, 3),
            "allpairs_oN2_pass16": round(p_ap, 4),
            "vl_o1_hash_unique_modes": round(u_vl, 3),
            "vl_o1_hash_pass16": round(p_vl, 4),
            "vl_vs_allpairs_ops_speedup": round(speedup_ops, 2),
            "allpairs_ops": ops["allpairs_oN2"],
            "vl_hash_ops": ops["t3_v2_vl_o1_hash"],
        },
        "prefill_669_batch12": {
            "hub_top12_free_kills": hub_kills,
            "layer_hash_diversity_free_kills": hash_prefill_kills,
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--mtd-runs-root", default="./mtd_runs")
    ap.add_argument("--out-dir", default="./evidence")
    ap.add_argument("--seed", type=int, default=20261219)
    args = ap.parse_args()

    t0 = time.perf_counter()
    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    records, corpus_meta = nh.load_nogood_corpus(
        pathlib.Path(args.repo_root),
        pathlib.Path(args.mtd_runs_root),
        exclude_thesis_isolated=True,
        sanitize_public_paths=True,
    )
    rich_all = [r for r in records if r["rich"]]
    a_nodes, a_layers, a_edges_all = nh.build_hypergraph_canonical(rich_all)
    a_w2 = [e for e in a_edges_all if len(e) >= 2]

    prereg = {
        "schema_version": "pvft-traffic-remake-v2-prereg/v1",
        "experiment_id": "PVFT-TRAFFIC-REMAKE-V2-01",
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "seed": args.seed,
        "source_pins": corpus_meta["source_pins"],
    }
    prereg_p = out_dir / "PREREGISTRATION.json"
    if prereg_p.exists():
        os.chmod(prereg_p, 0o644)
    prereg_p.write_text(json.dumps(prereg, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.chmod(prereg_p, 0o444)

    t1 = eval_t1_v2_lwr_with_deadband(seed=args.seed)
    t2 = eval_t2_v2_well_switch(seed=args.seed)
    t3 = eval_t3_v2_vl_hash_3surface(len(a_nodes), a_nodes, a_layers, a_w2, seed=args.seed)

    scorecard = {
        "T1_V2_LWR_SONAR_WITH_CREST_DEADBAND": t1["verdict"],
        "T2_V2_STRING_GAIN_WELL_SWITCH": t2["verdict"],
        "T3_V2_VL_O1_HASH_DECODE_M81": t3["decode_vl_verdict"],
        "T3_V2_PREFILL_DIVERSITY_REJECTED": "CONFIRMED_NO_PREFILL" if t3["prefill_no_confirmed"] else "REFUTED",
    }
    report = {
        "schema_version": "pvft-traffic-remake-v2-report/v1",
        "experiment_id": "PVFT-TRAFFIC-REMAKE-V2-01",
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "scorecard": scorecard,
        "primitives": {"T1_V2": t1, "T2_V2": t2, "T3_V2": t3},
    }
    res_p = out_dir / "traffic_remake_v2_results.json"
    res_p.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    sums = [f"{sha256_file(out_dir / fn)}  {fn}" for fn in ("PREREGISTRATION.json", "traffic_remake_v2_results.json")]
    (out_dir / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
