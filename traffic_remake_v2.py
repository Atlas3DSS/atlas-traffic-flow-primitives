#!/usr/bin/env python3
"""Targeted V2 remake suite derived from V1 falsification failure shapes.

Implements ``PVFT-TRAFFIC-REMAKE-V2-01``:

- T1-V2: LWR shockwave mirror with crest deadband and probe cooldown.
- T2-V2: Local string-stability gain switch (``g_hat < 0.95 -> M80``,
  ``g_hat >= 0.95 -> M81``).
- T3-V2: O(1) VL/N-gram hash headway evaluated on Decode/M81 rollouts versus
  hub-dominated Prefill batching on the 669-nogood Atlas hypergraph.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import random
import statistics
import sys
import time
from typing import Any, Dict, List, Sequence, Set, Tuple


def _load_nogood_hypergraph() -> Any:
    """Import sibling ``nogood_hypergraph_slip`` when available.

    Returns:
        Imported ``nogood_hypergraph_slip`` module.

    Raises:
        ModuleNotFoundError: If ``atlas-nogood-hypergraph`` is neither on
            ``sys.path`` nor present as a sibling directory.
    """
    sibling = (
        pathlib.Path(__file__).resolve().parent.parent
        / "atlas-nogood-hypergraph"
    )
    if sibling.is_dir() and str(sibling) not in sys.path:
        sys.path.insert(0, str(sibling))
    try:
        import nogood_hypergraph_slip as nh_mod
    except ModuleNotFoundError as exc:
        raise ModuleNotFoundError(
            "nogood_hypergraph_slip is required for T3-V2 prefill and CLI "
            "corpus regeneration. Clone atlas-nogood-hypergraph as a sibling "
            "directory or add it to PYTHONPATH."
        ) from exc
    return nh_mod


try:
    nh: Any = _load_nogood_hypergraph()
except ModuleNotFoundError:
    nh = None


def sha256_file(path: pathlib.Path) -> str:
    """Compute the hex SHA-256 digest of a file.

    Args:
        path: Path to the file to hash.

    Returns:
        Lowercase 64-character hexadecimal SHA-256 digest.

    Raises:
        OSError: If the file cannot be read.
    """
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ===========================================================================
# T1-V2: LWR Shockwave Mirror WITH Crest Deadband & Probe Cooldown
# ===========================================================================
def eval_t1_v2_lwr_with_deadband(seed: int = 20261219) -> Dict[str, Any]:
    """Evaluate the T1-V2 LWR crest-deadband sonar controller.

    Adds a 14-tick crest lock cooldown and drop-triggered backoff to the V1
    LWR controller across the same four shifting ``rho_c`` phases
    (``8 -> 3 -> 6 -> 3``).

    Args:
        seed: Base random seed for reproducible Gaussian measurement jitter.

    Returns:
        Result dictionary containing primitive ID, kill gate, verdict,
        throughput ratio, p99 reductions, and per-policy metrics.
    """
    phases = [(120, 8.0), (120, 3.0), (120, 6.0), (120, 3.0)]
    rho_c_schedule: List[float] = []
    for dur, rc in phases:
        rho_c_schedule.extend([rc] * dur)

    def fundamental_diagram(
        rho: float,
        rho_c: float,
        noise_rng: random.Random,
    ) -> Tuple[float, float]:
        """Compute noisy throughput and latency on the LWR diagram.

        Args:
            rho: Active concurrency / lane density.
            rho_c: Current regime critical density.
            noise_rng: Random generator for multiplicative measurement jitter.

        Returns:
            Tuple ``(throughput, latency)`` floored at ``1.0``.
        """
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
        """Simulate one admission policy across the 480-tick schedule.

        Args:
            name: Policy identifier (``fixed_4``, ``fixed_8``,
                ``static_util_70pct``, or ``t1_v2_lwr_deadband``).

        Returns:
            Summary dictionary with mean throughput, p50/p99 latency,
            jam fraction, and backpressure event count.
        """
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
                    # Stay parked on crest unless regime shift drops q by >8%
                    # or latency exceeds 18.
                    if (q < 0.92 * parked_q) or (lat > 18.0):
                        bp_events += 1
                        cooldown = 0
                        prev_rho, prev_q = rho, q
                        rho = max(1.0, rho - 1.0)
                    else:
                        cooldown -= 1
                        if cooldown == 0:
                            # Gentle 1-lane upward sonar ping to detect
                            # widened rho_c.
                            prev_rho, prev_q, parked_q = rho, q, q
                            rho = min(10.0, rho + 1.0)
                else:
                    drho = rho - prev_rho
                    dq = q - prev_q
                    if abs(drho) > 1e-6:
                        c_hat = dq / drho
                        if drho > 0:
                            if c_hat > 2.5 and lat <= 16.0:
                                prev_rho, prev_q, parked_q = rho, q, q
                                rho = min(10.0, rho + 1.0)
                            else:
                                bp_events += 1
                                prev_rho, prev_q = rho, q
                                rho = max(1.0, rho - 1.0)
                                parked_q = prev_q
                                cooldown = 14
                        else:
                            if c_hat < -1.0 or lat > 17.0:
                                bp_events += 1
                                prev_rho, prev_q = rho, q
                                rho = max(1.0, rho - 1.0)
                            else:
                                parked_q = q
                                cooldown = 14

        ls = sorted(lats)
        p99_idx = min(len(ls) - 1, int(0.99 * len(ls)))
        return {
            "mean_throughput": round(statistics.mean(qs), 3),
            "p50_latency": round(ls[len(ls) // 2], 3),
            "p99_latency": round(ls[p99_idx], 3),
            "jam_fraction": round(jam_ticks / len(rho_c_schedule), 4),
            "backpressure_events": bp_events,
        }

    fixed_names = ("fixed_4", "fixed_8", "static_util_70pct")
    pols = {p: run_policy(p) for p in fixed_names + ("t1_v2_lwr_deadband",)}
    best_fixed_q = max(pols[p]["mean_throughput"] for p in fixed_names)
    t1 = pols["t1_v2_lwr_deadband"]
    q_ratio = t1["mean_throughput"] / max(1e-9, best_fixed_q)
    util_p99 = max(1e-9, pols["static_util_70pct"]["p99_latency"])
    f8_p99 = max(1e-9, pols["fixed_8"]["p99_latency"])
    p99_red_util = 1.0 - (t1["p99_latency"] / util_p99)
    p99_red_f8 = 1.0 - (t1["p99_latency"] / f8_p99)
    passed = (
        (q_ratio >= 0.96)
        and (p99_red_util >= 0.60)
        and (p99_red_f8 >= 0.60)
    )
    return {
        "primitive": "T1_V2_LWR_SONAR_WITH_CREST_DEADBAND",
        "kill_gate": (
            ">=96% of best fixed throughput AND >=60% p99 cut vs static util "
            "& fixed_8 across shifting rho_c"
        ),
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
    """Evaluate the T2-V2 1-bit local string-stability gain switch.

    Benchmarks online gain switching (``g_hat < 0.95 -> M80`` walk down well,
    ``g_hat >= 0.95 -> M81`` jump out) across 400 mixed landscapes (200
    contractive, 200 string-unstable) with a 10-step budget and solve
    threshold ``e <= 0.08``.

    Args:
        seed: Base random seed for reproducible episode generation.

    Returns:
        Result dictionary containing primitive ID, kill gate, verdict,
        best baseline comparison, and per-policy solve rates and mean steps.

    Raises:
        ValueError: If an unknown policy identifier is passed internally.
    """
    rng = random.Random(seed + 222)
    n_ep = 400
    budget = 10
    solve_eps = 0.08

    episodes = []
    for i in range(n_ep):
        in_good_well = i % 2 == 0
        g_init = (
            rng.uniform(0.45, 0.68)
            if in_good_well
            else rng.uniform(1.05, 1.45)
        )
        e0 = rng.uniform(0.55, 0.95)
        jumps = []
        for _ in range(budget + 2):
            u = rng.random()
            if u < 0.10:
                jumps.append((True, 0.5, 0.05))
            elif u < 0.55:
                jumps.append(
                    (True, rng.uniform(0.45, 0.68), rng.uniform(0.45, 0.85))
                )
            else:
                jumps.append(
                    (False, rng.uniform(1.05, 1.45), rng.uniform(0.55, 0.95))
                )
        episodes.append((in_good_well, g_init, e0, jumps))

    def eval_pol(pol: str) -> Dict[str, Any]:
        """Evaluate one search policy across all 400 mixed episodes.

        Args:
            pol: Policy identifier (``always_m80``, ``always_m81``,
                ``fixed_half_m80_then_m81``, ``fixed_alt_m81_m80``, or
                ``t2_v2_gain_switch``).

        Returns:
            Dictionary with overall, good-well, and unstable-well solve rates
            plus mean steps used.

        Raises:
            ValueError: If ``pol`` is unrecognized.
        """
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
                        action = "m80"
                    else:
                        g_hat = e / max(1e-9, prev_e)
                        action = "m80" if g_hat < 0.95 else "m81"
                else:
                    raise ValueError(pol)

                if action == "m80":
                    prev_e = e
                    e = min(3.0, e * g)
                else:
                    _, g, e = jumps[j_idx]
                    j_idx += 1
                    prev_e = None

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

    baselines = (
        "always_m80",
        "always_m81",
        "fixed_half_m80_then_m81",
        "fixed_alt_m81_m80",
    )
    pols = {p: eval_pol(p) for p in baselines + ("t2_v2_gain_switch",)}
    best_base_name = max(
        baselines, key=lambda k: pols[k]["overall_solve_rate"]
    )
    best_base = pols[best_base_name]
    sw = pols["t2_v2_gain_switch"]
    delta_pp = round(
        100.0 * (sw["overall_solve_rate"] - best_base["overall_solve_rate"]),
        2,
    )
    faster = sw["mean_steps"] < best_base["mean_steps"]
    passed = (delta_pp >= 5.0) and faster
    return {
        "primitive": "T2_V2_STRING_GAIN_WELL_SWITCH",
        "kill_gate": (
            "Beat best baseline (Always-M80/M81/Fixed-Splits) by >= +5.0 pp "
            "overall solve rate AND strictly fewer mean steps"
        ),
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
    """Evaluate T3-V2 O(1) hash headway on Decode/M81 versus Prefill batching.

    Compares exact O(1) hash-set anti-bunching against i.i.d., sliding window
    ``k=3``, and O(N^2) all-pairs on skewed Decode/M81 rollouts, and verifies
    that diversity hashing loses to static hub targeting on hub-dominated
    Prefill hypergraph probing.

    Args:
        n_nodes: Number of vertices in the canonical hypergraph.
        nodes: Ordered sequence of canonical primitive names.
        node_to_layer: Mapping from primitive name to architectural layer.
        edges: Hyperedges of width >= 2 as tuples of vertex indices.
        seed: Base random seed for reproducible rollout sampling.

    Returns:
        Result dictionary with Decode/M81 verdict, Prefill rejection flag,
        and per-surface comparison metrics.

    Raises:
        ModuleNotFoundError: If ``nogood_hypergraph_slip`` is unavailable.
    """
    nh_mod = nh if nh is not None else _load_nogood_hypergraph()
    k_modes = 12
    n_roll = 16
    mode_probs = [0.65] + [0.35 / (k_modes - 1)] * (k_modes - 1)

    def sample_mode(lrng: random.Random) -> int:
        """Draw a mode index from the skewed 12-mode distribution.

        Args:
            lrng: Random number generator instance.

        Returns:
            Sampled mode index in ``[0, k_modes - 1]``.
        """
        u = lrng.random()
        cdf = 0.0
        for mi, prob in enumerate(mode_probs):
            cdf += prob
            if u <= cdf:
                return mi
        return k_modes - 1

    pol_names = (
        "iid",
        "daganzo_window_k3",
        "allpairs_oN2",
        "t3_v2_vl_o1_hash",
    )
    uniq: Dict[str, List[int]] = {p: [] for p in pol_names}
    pass16: Dict[str, List[int]] = {p: [] for p in pol_names}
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
                        ops[pol] += 1
                        if cand not in seen_hash:
                            break
                        cand = sample_mode(lrng)
                chosen.append(cand)
                seen_hash.add(cand)
            uniq[pol].append(len(set(chosen)))
            pass16[pol].append(int(target in chosen))

    # Surface 2: Prefill / Hub-Dominated 669-Nogood Batch-12.
    v_to_e: List[Set[int]] = [set() for _ in range(n_nodes)]
    for ei, edge in enumerate(edges):
        for v in edge:
            v_to_e[v].add(ei)
    active = [v for v in range(n_nodes) if v_to_e[v]]
    deg_order = sorted(active, key=lambda v: (-len(v_to_e[v]), v))
    hub_kills = nh_mod.simulate_cdcl_unit_prop_cascade(
        n_nodes, nodes, node_to_layer, edges, deg_order[:12]
    )["n_free_kills"]

    by_layer: Dict[str, List[int]] = {}
    for v in deg_order:
        by_layer.setdefault(node_to_layer[nodes[v]], []).append(v)
    hash_prefill_batch: List[int] = []
    for round_i in range(2):
        for l_name in sorted(by_layer.keys()):
            if round_i < len(by_layer[l_name]):
                hash_prefill_batch.append(by_layer[l_name][round_i])
    hash_prefill_kills = nh_mod.simulate_cdcl_unit_prop_cascade(
        n_nodes, nodes, node_to_layer, edges, hash_prefill_batch
    )["n_free_kills"]

    u_vl = statistics.mean(uniq["t3_v2_vl_o1_hash"])
    u_ap = statistics.mean(uniq["allpairs_oN2"])
    p_vl = statistics.mean(pass16["t3_v2_vl_o1_hash"])
    p_ap = statistics.mean(pass16["allpairs_oN2"])
    speedup_ops = ops["allpairs_oN2"] / max(1, ops["t3_v2_vl_o1_hash"])
    decode_pass = (
        (u_vl / u_ap >= 0.99)
        and (p_vl / p_ap >= 0.99)
        and (speedup_ops >= 5.0)
    )
    prefill_no_confirmed = hash_prefill_kills < hub_kills

    return {
        "primitive": "T3_V2_VL_O1_HASH_3SURFACE",
        "kill_gate": (
            "Decode/M81: >=99% of O(N^2) unique modes & pass@16 at >=5x "
            "fewer ops; Prefill: confirm diversity hash < Hub targeting"
        ),
        "decode_vl_verdict": "SURVIVED" if decode_pass else "FALSIFIED",
        "prefill_no_confirmed": prefill_no_confirmed,
        "decode_m81": {
            "iid_unique_modes": round(statistics.mean(uniq["iid"]), 3),
            "iid_pass16": round(statistics.mean(pass16["iid"]), 4),
            "window_k3_unique_modes": round(
                statistics.mean(uniq["daganzo_window_k3"]), 3
            ),
            "window_k3_pass16": round(
                statistics.mean(pass16["daganzo_window_k3"]), 4
            ),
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
    """Run the full V2 remake suite and emit JSON evidence artifacts.

    Raises:
        ModuleNotFoundError: If ``nogood_hypergraph_slip`` is not importable.
        OSError: If output files or corpus inputs cannot be accessed.
    """
    nh_mod = nh if nh is not None else _load_nogood_hypergraph()
    ap = argparse.ArgumentParser(
        description="Run PVFT-TRAFFIC-REMAKE-V2-01 falsification suite."
    )
    ap.add_argument("--repo-root", default=".")
    ap.add_argument("--mtd-runs-root", default="./mtd_runs")
    ap.add_argument("--out-dir", default="./evidence")
    ap.add_argument("--seed", type=int, default=20261219)
    args = ap.parse_args()

    t0 = time.perf_counter()
    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    records, corpus_meta = nh_mod.load_nogood_corpus(
        pathlib.Path(args.repo_root),
        pathlib.Path(args.mtd_runs_root),
        exclude_thesis_isolated=True,
        sanitize_public_paths=True,
    )
    rich_all = [r for r in records if r["rich"]]
    a_nodes, a_layers, a_edges_all = nh_mod.build_hypergraph_canonical(
        rich_all
    )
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
    prereg_p.write_text(
        json.dumps(prereg, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    os.chmod(prereg_p, 0o444)

    t1 = eval_t1_v2_lwr_with_deadband(seed=args.seed)
    t2 = eval_t2_v2_well_switch(seed=args.seed)
    t3 = eval_t3_v2_vl_hash_3surface(
        len(a_nodes), a_nodes, a_layers, a_w2, seed=args.seed
    )

    prefill_verdict = (
        "CONFIRMED_NO_PREFILL" if t3["prefill_no_confirmed"] else "REFUTED"
    )
    scorecard = {
        "T1_V2_LWR_SONAR_WITH_CREST_DEADBAND": t1["verdict"],
        "T2_V2_STRING_GAIN_WELL_SWITCH": t2["verdict"],
        "T3_V2_VL_O1_HASH_DECODE_M81": t3["decode_vl_verdict"],
        "T3_V2_PREFILL_DIVERSITY_REJECTED": prefill_verdict,
    }
    report = {
        "schema_version": "pvft-traffic-remake-v2-report/v1",
        "experiment_id": "PVFT-TRAFFIC-REMAKE-V2-01",
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "scorecard": scorecard,
        "primitives": {"T1_V2": t1, "T2_V2": t2, "T3_V2": t3},
    }
    res_p = out_dir / "traffic_remake_v2_results.json"
    res_p.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    sums = [
        f"{sha256_file(out_dir / fn)}  {fn}"
        for fn in (
            "PREREGISTRATION.json",
            "traffic_remake_v2_results.json",
        )
    ]
    (out_dir / "SHA256SUMS.txt").write_text(
        "\n".join(sums) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
