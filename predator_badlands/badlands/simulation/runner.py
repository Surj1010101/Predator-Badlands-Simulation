from __future__ import annotations

from dataclasses import dataclass
from typing import List, Dict, Tuple, Optional
import os
import statistics as stats
import matplotlib
import matplotlib.pyplot as plt

from badlands.config import SimulationConfig
from badlands.simulation.engine_rl import SimulationEngine, EpisodeTrace


@dataclass
class SummaryStats:
    runs: int
    mean_survival: float
    stdev_survival: float
    mean_honour: float
    stdev_honour: float
    defeat_rate: float


def summarise(traces: List[EpisodeTrace]) -> SummaryStats:
    survival = [t.survival_steps for t in traces]
    honour = [t.final_honour for t in traces]
    defeats = [1 if t.adversary_defeated else 0 for t in traces]

    return SummaryStats(
        runs=len(traces),
        mean_survival=stats.mean(survival),
        stdev_survival=stats.pstdev(survival),
        mean_honour=stats.mean(honour),
        stdev_honour=stats.pstdev(honour),
        defeat_rate=stats.mean(defeats),
    )


def average_honour_curve(traces: List[EpisodeTrace]) -> List[float]:
    max_len = max(len(t.honour_over_time) for t in traces)
    curve: List[float] = []
    for i in range(max_len):
        vals = []
        for t in traces:
            vals.append(t.honour_over_time[i] if i < len(t.honour_over_time) else t.honour_over_time[-1])
        curve.append(stats.mean(vals))
    return curve


def plot_results(traces: List[EpisodeTrace], title_prefix: str, save_dir: Optional[str] = None, show: bool = True) -> None:
    summary = summarise(traces)
    curve = average_honour_curve(traces)

    if not show:
        matplotlib.use("Agg", force=True)

    if save_dir:
        os.makedirs(save_dir, exist_ok=True)

    #survival histogram
    plt.figure()
    plt.hist([t.survival_steps for t in traces], bins=10)
    plt.xlabel("Survival steps")
    plt.ylabel("Frequency")
    plt.title(f"{title_prefix} Survival (mean={summary.mean_survival:.1f})")
    if save_dir:
        plt.savefig(os.path.join(save_dir, f"{title_prefix.replace(' ', '_')}_survival.png"), bbox_inches="tight")
    if show:
        plt.show()
    plt.close()

    #honour curve
    plt.figure()
    plt.plot(curve)
    plt.xlabel("Step")
    plt.ylabel("Average honour")
    plt.title(f"{title_prefix} Honour progression")
    if save_dir:
        plt.savefig(os.path.join(save_dir, f"{title_prefix.replace(' ', '_')}_honour.png"), bbox_inches="tight")
    if show:
        plt.show()
    plt.close()

    #defeat rate bar
    plt.figure()
    plt.bar(["Defeat rate"], [summary.defeat_rate])
    plt.ylim(0, 1)
    plt.ylabel("Rate")
    plt.title(f"{title_prefix} Adversary defeat rate = {summary.defeat_rate:.2f}")
    if save_dir:
        plt.savefig(os.path.join(save_dir, f"{title_prefix.replace(' ', '_')}_defeat_rate.png"), bbox_inches="tight")
    if show:
        plt.show()
    plt.close()


def run_configuration(cfg: SimulationConfig, runs: int = 20, title: str = "Config", save_dir: Optional[str] = None, show_plots: bool = True) -> Tuple[List[EpisodeTrace], SummaryStats]:
    traces: List[EpisodeTrace] = []
    for i in range(runs):
        cfg.random_seed = (cfg.random_seed or 0) + i
        engine = SimulationEngine(cfg)
        trace = engine.run_episode()
        traces.append(trace)

    summary = summarise(traces)
    print(f"\n[{title}] runs={summary.runs}")
    print(f"  survival: mean={summary.mean_survival:.2f}, stdev={summary.stdev_survival:.2f}")
    print(f"  honour:   mean={summary.mean_honour:.2f}, stdev={summary.stdev_honour:.2f}")
    print(f"  defeat rate: {summary.defeat_rate:.2f}")

    plot_results(traces, title_prefix=title, save_dir=save_dir, show=show_plots)
    return traces, summary

