# How the synthetic experiment works

**Can a controller save data on average and still exceed its budget on individual frames?** Run the default example with 120 steps, seed 42 and 40 kB per step.

| Result | Fixed | Adaptive |
|---|---:|---:|
| Mean data per step | 24 kB | 19.8 kB |
| Error above 0.05 | 15 of 120 | 4 of 120 |
| Data above 40 kB | 0 of 120 | 9 of 120 |

The adaptive policy sends nothing on 36 steps and buys a full refresh on nine. Each refresh exceeds the 40 kB target. An application with a hard limit would need a different policy.

## Follow one decision

Both policies start at zero error and see the same sequence of simulated motion. Each step adds motion to the previous residual error, capped at 1. Motion is a uniform draw from 0.003 to 0.026, except for an 18% chance of a larger draw from 0.08 to 0.22.

| Action | Data per step | Residual error if accumulated drift is 0.20 |
|---|---:|---:|
| Reuse the previous view | 0 kB | 0.20 |
| Send a view update | 24 kB | 0.07 (35% of drift) |
| Refresh the scene | 64 kB | 0 |

The fixed policy always sends a view update. The adaptive policy chooses the smallest score, breaking ties in favour of less data. For residual error `e`, size `s` in kilobytes and budget `b` in kilobytes, the score is

```text
e / 0.05 + 0.55 × s / b + max(0, s − b) / b
```

At drift 0.20 and budget 40, the scores are 4.00, 1.73 and 1.48. Refresh wins. Its 64 kB counts as an overrun even though its residual error is zero. The chosen residual carries into the next step.

An outage is a step with residual error **strictly above 0.05**. An overrun is a step with data **strictly above the budget**. The API returns rates as fractions, so 0.125 means 12.5%.

## Your first experiment

Keep the seed and number of steps fixed. Try budgets of 20, 40 and 80 kB. Record both rates and the mean data used. Which policy would you choose if exceeding the budget even once were unacceptable? Check whether either policy meets that constraint at 20 kB.

These are illustrative assumptions. The simulator uses a scalar error and knows the outcome of each action exactly. It does not run a diffusion model, estimate uncertainty, measure network traffic or implement the active inference controller from a research paper. A later experiment could replay paired measurements from a real system and compare them separately.
