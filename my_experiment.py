"""Your first editable experiment. Run python3 my_experiment.py in Ubuntu."""
from app.experiment import simulate

# Edit this list. Can you find a smaller budget with no adaptive outages?
BUDGETS = [20, 40, 80]
SEED = 42
STEPS = 120


def main():
    print(f"Synthetic data | {STEPS} steps | seed {SEED}")
    print("Budget    Fixed outage    Adaptive outage    Adaptive kB/step    Over budget")
    for budget in BUDGETS:
        run = simulate(steps=STEPS, seed=SEED, budget_kb=budget)
        fixed, adaptive = run["fixed"], run["adaptive"]
        print(f"{budget:>4} kB    {fixed['outage_rate']:>10.1%}    "
              f"{adaptive['outage_rate']:>15.1%}    {adaptive['mean_kb']:>16.2f}    "
              f"{adaptive['over_budget_rate']:>11.1%}")


if __name__ == "__main__":
    main()
