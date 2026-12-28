# Compare two policies on the same events

Use this offline exercise to connect HoloLab to an experiment you have already run. Python reads the CSV locally. No web server, model or upload is required.

## 1. Check the synthetic example

In the HoloLab folder with the virtual environment active, run

```bash
python -m app.paired examples/paired_demo.csv
```

An outage means normalized error **strictly above 0.05**. Exactly 0.05 passes. The eight invented events should give the following results.

| Policy | Mean normalized error | Outage rate |
| --- | ---: | ---: |
| Fixed | 0.060 | 5/8 = 62.5% |
| Adaptive | 0.040 | 2/8 = 25.0% |

Adaptive has 37.5 percentage points fewer outages. Four events fail under fixed alone and one fails under adaptive alone. These five disagreements determine the change. One more event fails under both policies.

**Try it yourself.** Copy the demo CSV and change the adaptive value for synthetic-04 from 0.050 to 0.051. Predict both outage rates before running the command again. The fixed rate should stay at 62.5% and the adaptive rate should rise to 37.5%.

## 2. Use a HoloLab export or your own data

Start with the CSV exported from a HoloLab run. For research data, join both policies' measurements by event ID first. Each row must describe the same input, reference and error definition under both policies. Check that no events were silently lost or duplicated in the join.

Save one UTF-8 CSV with this exact header and between 1 and 10,000 rows. The sample values here are synthetic.

```csv
step,fixed_error,adaptive_error
scene-01,0.080,0.030
scene-02,0.040,0.060
```

Use a unique, nonempty text ID per row. Supply finite, nonnegative normalized errors, with lower values indicating better quality. Write 5% as 0.05. Use a metric for which a 0.05 threshold makes sense, or change `THRESHOLD` in `app/paired.py` before analyzing. The script does not convert raw similarity or quality scores into errors.

Keep private data outside your repository. In Ubuntu under WSL2, substitute your Windows account folder and actual filename in the next command.

```bash
python -m app.paired "/mnt/c/Users/YOUR_NAME/Downloads/my_run.csv"
```

## 3. Decide whether a statistical test is appropriate

HoloLab's simulation produces a time series. Adjacent steps can depend on previous ones, so **use descriptive results for that export**. The same issue arises when many views share a scene. Distinct row IDs alone do not establish independence.

For a study with one independent event per row and both policies evaluated on each event, you can add `--independent`. To practice with the invented rows, treat them as independent for this calculation.

```bash
python -m app.paired examples/paired_demo.csv --independent
```

The exact two-sided McNemar test gives **p = 0.375** for the example. It tests equal outage probabilities. Under the null, either policy is equally likely to be the only one to fail in a discordant pair. The test doubles the smaller binomial tail, capped at 1. If there are no disagreements, the script reports 1 and the data give no directional evidence. This test addresses the binary outage outcome. Mean error is a separate measure.
