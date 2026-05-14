
This readme file was refactor by me and ai 

# Predator: Badlands Simulation
#what you need
Python 3.12 or newer + matplotlib for the plots

##bash
pip install -r requirements.txt
```
##how to run it
Quick test (just checks everything works):
bash
python predator_badlands/run_tests.py
```

Full experiment with 20 runs - this takes a while but saves plots:
bash
python predator_badlands/run_tests.py --all --runs 20 --save-plots outputs/plots
```

If you want to see plots pop up (GUI):
bash
python predator_badlands/run_tests.py --all --plots
```

Comparison mode (with vs without learning):
##bash
python predator_badlands/run_tests.py --compare --runs 20 --save-plots outputs/plots
```

## what's inside
The main bits:
* `badlands/grid.py`the toroidal grid (wraps at edges like a torus)
* `badlands/agents/` all the agent types (Predators, Thia, wildlife, boss)
* `badlands/mechanics/` honour system, clan trials, survival/resource mechanics
* `badlands/learning/` qlearning implementation for Dek+Thia coordination
* `badlands/simulation/` the actual simulation loop and experiment runner
* `badlands/procedural/` runtime generation of hazards and changing patterns

##key features
The grid is 20x20 and wraps around (toroidal agents can walk off one edge and appear on the opposite side.

Agent types:
-Dek (protagonist Predator) 
-Father, Brother, and other clan members who can challenge Dek
-Thia (damaged synthetic - can't move on her own, provides knowledge/recon)
-Wildlife creatures that attack or degrade resources
-Ultimate Adversary (the boss)

Clan honor mechanicsDek gains/loses honor through hunts, trials, and following the Yautja code. Low honour = challenges from Father/Brother.
Survival stuff: movement and combat cost stamina, weather affects costs, traps do damage, resources are rare (medkits, energy cells, Thia repair parts).
The learning bit: Dek and Thia use Qlearning to adapt strategies. They share a "risk map" so Thia's recon helps Dek avoid danger. The adversary also adapts 
- if Dek keeps approaching from the same direction or rests too much, the boss counters it.

Procedural generation: traps spawn/decay during runtime, weather changes randomly, adversary patrol patterns shift every 25 steps.


