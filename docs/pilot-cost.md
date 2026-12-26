# How many cases would repay the setup cost?

Run the [90-day model](../pilot_cost.py) from Forecast Backtest with Python 3.12. It prints fictional JSON to stdout. Use only local fictional inputs. Exit 2 means invalid data.

~~~powershell
python -I -B -S pilot_cost.py --volume 240
python -I -B -S checks/check_pilot_cost.py
~~~

The [assumptions](../forecast/examples/pilot.json) describe a hypothetical repeatable step. All options use the same volume and baseline error cost within a scenario. The central estimate uses each option as written. Conservative and adverse cases change baseline error expense, increase expected residual expense, add review minutes and reduce gross time returned to a minimum of zero. Deferral keeps the baseline with no new expense or time returned. The same illustrative unit assumptions apply across processes. Replace them with independently reviewed estimates before drawing process-specific conclusions.

## Reconcile a scenario

All money is in integer USD cents. Implementation is a one-time outlay for the period. Other inputs are per case. Error costs are assumed average direct cash expenses, excluding staff time. Review uses existing staff capacity. No labor rate, revenue, adoption gain or financing effect enters the cash calculation.

* Multiply gross minutes less review minutes by volume to get net capacity. A negative result needs extra staff time.
* Subtract residual error expense and operating expense from baseline error expense per case to get contribution. Multiply by volume and subtract implementation once to get projected net cash.
* Break-even is the smallest **positive whole case count** with nonnegative cash. For positive contribution take the ceiling of setup divided by contribution, with a minimum of one. For zero contribution and zero setup every positive count ties, including deferral. Otherwise a nonpositive contribution has no break-even and returns JSON null.
* Only strictly positive net cash with nonnegative capacity earns REVIEW. A tie or shortfall gives NO_INVESTMENT. Authority stays with a human. This calculation cannot verify rights, control quality, real error incidence or available review time.

At 240 fictional cases, assistance costs 8,500 cents to set up and 11 cents per case to operate. In the central case 110 − 30 − 11 leaves 69 cents per case. At 123 cases cash is −13 cents. At 124 it is +56 cents.

| Scenario | Review minutes | Net minutes | Break-even cases | Net cash in cents |
| --- | ---: | ---: | ---: | ---: |
| Conservative | 720 | 720 | 198 | 1,820 |
| Central | 480 | 1,200 | 124 | 8,060 |
| Adverse | 1,440 | −480 | None | −10,180 |

For a sensitivity test use `--assumptions PATH` with a local copy. Retain the three scenario names and all five interventions. Each input and adjusted per-case value must be a whole number from zero to ten million. The integrated advisory example separately checks the reviewed edition. A changed cost file withdraws its dependent claims.
