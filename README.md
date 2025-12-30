# Predator-Badlands-Simulation

A multi-agent reinforcement learning simulation implementing the Predator: Badlands narrative environment. Features toroidal grid navigation, clan honour mechanics, survival systems, and adaptive adversary behaviour.

## Requirements

- Python 3.12+
- matplotlib (for plotting)

## Installation

```bash
pip install -r requirements.txt
```

## Running the Simulation

### Full test suite with 20-run experiments (headless, saves plots)
```bash
python predator_badlands/run_tests.py --all --runs 20 --save-plots outputs/plots
```

### Components + single episode + multi-run batch (headless)
```bash
python predator_badlands/run_tests.py --runs 20 --save-plots outputs/plots
```

### Comparison experiment only (with/without learning, headless)
```bash
python predator_badlands/run_tests.py --compare --runs 20 --save-plots outputs/plots
```

### Show plots interactively (GUI mode)
```bash
python predator_badlands/run_tests.py --all --plots
```

## Project Structure

- `badlands/grid.py` - Toroidal grid with wraparound and cell types
- `badlands/agents/` - Predator, Synthetic, and Adversary agents
- `badlands/mechanics/` - Honour, clan, survival, and resource systems
- `badlands/learning/` - Q-learning and multi-agent coordination
- `badlands/simulation/` - Simulation engines and experiment runners
- `badlands/procedural/` - Runtime hazard and pattern generation

## Features

- **Toroidal 20×20 grid** with wraparound edges
- **Agent types**: Predators (Dek, Father, Brother, clan), Synthetics (Thia), Wildlife, Ultimate Adversary
- **Clan honour system** with trials, challenges, and reputation tracking
- **Survival mechanics**: stamina/energy depletion, traps, weather hazards, rare resources
- **Online Q-learning**: Dek and Thia adapt strategies in real-time
- **Adversary adaptation**: Boss learns to counter repeated player strategies
- **Procedural generation**: Dynamic hazards and evolving patterns at runtime
- **Statistical evaluation**: 20+ run experiments with survival/honour metrics and plots
