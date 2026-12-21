# Predator: Badlands simulation

A multi-agent simulation on a 20x20 grid that wraps round at the edges (a torus), based on the film Predator: Badlands. Dek has to survive, keep his honour with his clan and beat an adaptive boss, with help from Thia, a damaged synthetic who can't move on her own but scouts and shares a risk map.

## Requirements

Python 3.12 or newer, plus matplotlib for the plots:

```bash
pip install -r requirements.txt
```

## How to run it

Quick check that everything works:

```bash
python predator_badlands/run_tests.py
```

Full experiment with 20 runs, saving the plots (this takes a while):

```bash
python predator_badlands/run_tests.py --all --runs 20 --save-plots outputs/plots
```

Show the plots in a window instead:

```bash
python predator_badlands/run_tests.py --all --plots
```

Compare runs with and without learning:

```bash
python predator_badlands/run_tests.py --compare --runs 20 --save-plots outputs/plots
```

## What's inside

- `badlands/grid.py`: the toroidal grid
- `badlands/agents/`: the agents (Predators, Thia, wildlife and the boss)
- `badlands/mechanics/`: honour, clan trials and survival rules
- `badlands/learning/`: Q-learning for Dek and Thia, and the boss's adaptation
- `badlands/simulation/`: the simulation loop and the experiment runner
- `badlands/procedural/`: traps, weather and patrol patterns generated during a run

## Key features

Agents:

- Dek: the main Predator
- Father, Brother and other clan members, who can challenge Dek
- Thia: a damaged synthetic who can't move on her own but gives recon
- Wildlife that attacks Dek or uses up resources
- The Ultimate Adversary: the boss

Honour: Dek gains or loses honour through hunts, trials and following the Yautja code, and low honour brings challenges from Father and Brother.

Survival: moving and fighting cost stamina, the weather changes those costs, traps do damage and resources are rare (medkits, energy cells and parts to repair Thia).

Learning: Dek and Thia use Q-learning and share a risk map, so Thia's recon helps Dek avoid danger. The boss adapts too: if Dek keeps approaching from the same direction or rests too much, it counters him.

Procedural world: traps spawn and decay during a run, the weather changes at random and the boss's patrol pattern shifts every 25 steps.

## Results

With 100 runs each (`--compare --runs 100`), learning lowered the boss-defeat rate from 91% to 80%, average survival from 41.5 to 38.9 steps and average honour from 59.7 to 54.7. Both versions choose actions the same way, so with learning off the empty Q-table makes the agents follow a fixed default. With learning on, every run starts a new engine, so the agents learn from scratch with at most 200 steps.
