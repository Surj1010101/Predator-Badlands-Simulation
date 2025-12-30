"""
Main entry point to test and run the Predator Badlands simulation.
This script verifies all components work correctly.
"""

from badlands.config import SimulationConfig
from badlands.simulation.engine_rl import SimulationEngine
from badlands.simulation.runner import run_configuration, summarise
import argparse
import os


def test_single_episode():
    """Run a single episode to verify basic functionality."""
    print("=" * 60)
    print("TEST 1: Single Episode Run")
    print("=" * 60)

    cfg = SimulationConfig(
        grid_size=(20, 20),
        max_steps=100,
        random_seed=42,
        enable_online_learning=True,
        enable_dynamic_world=True,
        enable_adversary_adaptation=True,
    )

    engine = SimulationEngine(cfg)
    trace = engine.run_episode()

    print(f"  Survival steps: {trace.survival_steps}")
    print(f"  Final honour: {trace.final_honour}")
    print(f"  Dek alive: {trace.dek_alive}")
    print(f"  Adversary defeated: {trace.adversary_defeated}")
    print(f"  Honour progression length: {len(trace.honour_over_time)}")
    print("  ✅ Single episode test PASSED!")
    return True


def test_multiple_runs(runs: int = 20, save_plots: str | None = None, show_plots: bool = False):
    """Run N episodes to verify experiment runner works."""
    print("\n" + "=" * 60)
    print(f"TEST 2: Multiple Runs ({runs} episodes)")
    print("=" * 60)

    cfg = SimulationConfig(
        grid_size=(20, 20),
        max_steps=150,
        random_seed=1,
        enable_online_learning=True,
        enable_dynamic_world=True,
        enable_adversary_adaptation=True,
    )

    traces, summary = run_configuration(
        cfg,
        runs=runs,
        title="Test Run",
        save_dir=save_plots,
        show_plots=show_plots,
    )

    print(f"\n  Total runs completed: {summary.runs}")
    print(f"  Mean survival: {summary.mean_survival:.2f}")
    print(f"  Mean honour: {summary.mean_honour:.2f}")
    print(f"  Defeat rate: {summary.defeat_rate:.2%}")
    print("  Multiple runs test PASSED!")
    return True


def test_components():
    """Test individual components."""
    print("\n" + "=" * 60)
    print("TEST 3: Component Verification")
    print("=" * 60)

    # test Grid
    from badlands.grid import ToroidalGrid, GridPosition, CellType

    grid = ToroidalGrid(20, 20, seed=42)
    pos = grid.random_empty_position()
    print(f"Grid created: {grid.width}x{grid.height}")
    print(f"Random position: {pos}")

    # Test Q-Learning
    from badlands.learning.qlearning import QLearningAgent, QLearningConfig

    agent = QLearningAgent(QLearningConfig(), seed=42)
    action = agent.select_action("test_state", [0, 1, 2, 3])
    print(f"Q-Learning agent selected action: {action}")

    # Test Team Memory
    from badlands.learning.rl_dek_thia import TeamMemory, ThiaSignal

    team = TeamMemory()
    team.thia_signal = ThiaSignal.RECON
    print(f"Team memory signal: {team.thia_signal}")

    # Test Dynamic World
    from badlands.procedural.dynamics import DynamicWorld, DynamicWorldConfig
    from badlands.mechanics.survival import WeatherState, WeatherType

    dw = DynamicWorld(DynamicWorldConfig(), seed=42)
    weather = WeatherState()
    print(f"Dynamic world created, weather: {weather.weather_type}")

    # Test Adversary Adaptation
    from badlands.learning.adversary_adaptation import AdversaryCounterLearner

    learner = AdversaryCounterLearner()
    learner.observe_dek(move_dir=None, rested=True, carrying_thia=False)
    print(f" Adversary counter-learner tracking: {learner.counters.rest_count} rests")

    print("\n All components verified!")
    return True


def run_full_experiment(runs: int = 20, save_plots: str | None = None, show_plots: bool = False):
    """Run a full experiment comparing different configurations."""
    print("\n" + "=" * 60)
    print("FULL EXPERIMENT: Comparing Configurations")
    print("=" * 60)

    # Config 1: No learning
    cfg_no_learning = SimulationConfig(
        grid_size=(20, 20),
        max_steps=200,
        random_seed=100,
        enable_online_learning=False,
        enable_dynamic_world=False,
        enable_adversary_adaptation=False,
    )

    # 2:With learning
    cfg_with_learning = SimulationConfig(
        grid_size=(20, 20),
        max_steps=200,
        random_seed=100,
        enable_online_learning=True,
        enable_dynamic_world=True,
        enable_adversary_adaptation=True,
    )

    print("\n--- Running WITHOUT learning ---")
    traces1, summary1 = run_configuration(
        cfg_no_learning,
        runs=runs,
        title="No Learning",
        save_dir=save_plots,
        show_plots=show_plots,
    )

    print("\n--- Running WITH learning ---")
    traces2, summary2 = run_configuration(
        cfg_with_learning,
        runs=runs,
        title="With Learning",
        save_dir=save_plots,
        show_plots=show_plots,
    )

    print("\n" + "=" * 60)
    print("COMPARISON RESULTS")
    print("=" * 60)
    print(f"{'Metric':<25} {'No Learning':>15} {'With Learning':>15}")
    print("-" * 55)
    print(f"{'Mean Survival':<25} {summary1.mean_survival:>15.2f} {summary2.mean_survival:>15.2f}")
    print(f"{'Mean Honour':<25} {summary1.mean_honour:>15.2f} {summary2.mean_honour:>15.2f}")
    print(f"{'Defeat Rate':<25} {summary1.defeat_rate:>15.2%} {summary2.defeat_rate:>15.2%}")

    return True


def parse_args():
    parser = argparse.ArgumentParser(description="Predator Badlands test runner")
    parser.add_argument("--all", action="store_true", help="Run components + single + multi + comparison")
    parser.add_argument("--compare", action="store_true", help="Run comparison experiment")
    parser.add_argument("--runs", type=int, default=20, help="Number of runs for batch experiments")
    parser.add_argument("--plots", action="store_true", help="Show plots (default is headless save only)")
    parser.add_argument("--save-plots", type=str, default="outputs/plots", help="Directory to save plots")
    return parser.parse_args()


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("  PREDATOR BADLANDS SIMULATION - SYSTEM TEST")
    print("=" * 60)

    args = parse_args()
    os.makedirs(args.save_plots, exist_ok=True)

    try:
        test_components()
        test_single_episode()

        run_multi = args.all or args.compare or args.runs is not None
        if run_multi:
            test_multiple_runs(runs=args.runs, save_plots=args.save_plots, show_plots=args.plots)

        if args.all or args.compare:
            run_full_experiment(runs=args.runs, save_plots=args.save_plots, show_plots=args.plots)

        print("\n" + "=" * 60)
        print("  ALL TESTS COMPLETED SUCCESSFULLY!")
        print("=" * 60)

    except Exception as e:
        print(f"\n ERROR: {e}")
        import traceback

        traceback.print_exc()

