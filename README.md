# Predator-Badlands-Simulation

# Full headless with saved plots
python predator_badlands/run_tests.py --all --runs 20 --save-plots outputs/plots

# Justcomponents + single + 20-run batch, headless
python predator_badlands/run_tests.py --runs 20 --save-plots outputs/plots

# Comparison only, headless
python predator_badlands/run_tests.py --compare --runs 20 --save-plots outputs/plots

#show plots interactively
python predator_badlands/run_tests.py --all --plots