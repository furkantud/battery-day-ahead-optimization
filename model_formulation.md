# Model Formulation

Every day is optimised on its own, because the day-ahead auction is held once per day. All prices of the day are known to the model (perfect foresight), so the revenue is an upper bound.

## Notation

| Symbol | Meaning | Name in the code |
|---|---|---|
| $`t`$ | Quarter-hour of the day, $`t = 0, \dots, T-1`$ | `m.T` |
| $`\Delta`$ | Length of one step, 0.25 h | `step_hours` |
| $`p_t`$ | Day-ahead price in EUR/MWh | `da_price_eur_mwh` |
| $`P`$ | Maximum charge and discharge power in MW | `power_max` |
| $`E`$ | Usable storage capacity in MWh | `energy_max` |
| $`\eta_{rt}`$ | Round-trip efficiency | `round_trip_efficiency` |
| $`\eta`$ | Efficiency of one direction, $`\eta = \sqrt{\eta_{rt}}`$ | `eta` |
| $`L_{start}`$ | Storage level at the start and end of the day in MWh | `level_start_share` × `energy_max` |

## Model 1: LP

File: `models/lp_model.py`

**Variables**

| Symbol | Meaning | Range |
|---|---|---|
| $`c_t`$ | Charge in MW, measured at the grid | $`0 \leq c_t \leq P`$ |
| $`d_t`$ | Discharge in MW, measured at the grid | $`0 \leq d_t \leq P`$ |
| $`L_t`$ | Storage level at the end of step $`t`$ in MWh | $`0 \leq L_t \leq E`$ |

**Objective**

Maximise the revenue from selling power minus the cost of buying power:

```math
\max \sum_{t} p_t \cdot (d_t - c_t) \cdot \Delta
```

**Constraints**

Storage balance: charging loses energy on the way in, discharging on the way out. For the first step, $`L_{t-1}`$ is replaced by $`L_{start}`$.

```math
L_t = L_{t-1} + \eta \cdot c_t \cdot \Delta - \frac{d_t \cdot \Delta}{\eta}
```

End level: the day ends with the level it started with, so that all days are independent and comparable.

```math
L_{T-1} = L_{start}
```

**Known weakness**

Nothing forbids charging and discharging in the same step. At a negative price this pays off: the battery is paid for consuming power and burns it through its losses. Model 2 forbids it.

## Model 2: MILP

File: `models/milp_model.py`

Model 1 plus a binary variable and a wear cost. In the notebook it is solved twice: without wear cost (2a) and with wear cost (2b).

**New parameter**

| Symbol | Meaning | Name in the code |
|---|---|---|
| $`k`$ | Wear cost in EUR per MWh discharged | `wear_cost` |

**Derivation of the wear cost**

The storage cost is spread over all the energy the battery can discharge in its life.

```math
k = \frac{\text{storage cost per MWh}}{\text{number of full cycles}} = \frac{100{,}000}{8{,}000} = 12.5 \ \text{EUR/MWh}
```

- Storage cost: 100,000 EUR/MWh ([DEA, p. 183, table 14](README.md#dea))
- Full cycles: 8,000, own assumption, middle of the range for LFP cells ([DEA, p. 164, table 1](README.md#dea))
- Simplified: every cycle counts the same, no ageing without use, no residual value

**New variable**

| Symbol | Meaning | Range |
|---|---|---|
| $`u_t`$ | 1 = the battery may charge, 0 = it may discharge | $`u_t \in \{0, 1\}`$ |

**Changed objective**

Revenue minus wear cost:

```math
\max \sum_{t} \left[ p_t \cdot (d_t - c_t) - k \cdot d_t \right] \cdot \Delta
```

**New constraints**

The battery either charges or discharges:

```math
c_t \leq P \cdot u_t
```

```math
d_t \leq P \cdot (1 - u_t)
```

- $`u_t = 1`$: the second constraint forces $`d_t = 0`$
- $`u_t = 0`$: the first constraint forces $`c_t = 0`$

The storage balance and the end level are the same as in model 1.

## Model 3: MILP with FCR

File: `models/milp_w_fcr_model.py`

Model 2 with wear cost, plus frequency containment reserve (FCR). In every 4-hour block the battery can reserve power for FCR and is paid for it. The reserved power is not available for the day-ahead market.

**New parameters**

| Symbol | Meaning | Name in the code |
|---|---|---|
| $`b(t)`$ | 4-hour block that contains step $`t`$, $`b = 0, \dots, 5`$ | `block` |
| $`q_b`$ | FCR price in EUR per MW and block | `fcr_price_eur_mw` |
| $`\alpha`$ | Battery power needed per MW of FCR, 1.25 | `fcr_power_factor` |
| $`h`$ | Energy kept free per MW of FCR, 1/3 h | `fcr_energy_hours` |

The values of $`\alpha`$ and $`h`$ follow the German prequalification conditions for units with limited energy storage ([TSOs, p. 68 and 69, formulas 3.7 to 3.9](README.md#tsos)).

**New variable**

| Symbol | Meaning | Range |
|---|---|---|
| $`r_b`$ | Power reserved for FCR in block $`b`$ in MW | whole number, $`r_b \geq 0`$ |

**Changed objective**

The objective of model 2 plus the FCR revenue:

```math
\max \sum_{t} \left[ p_t \cdot (d_t - c_t) - k \cdot d_t \right] \cdot \Delta + \sum_{b} q_b \cdot r_b
```

**New constraints**

Power: FCR is symmetric, so the reserved power must be free in both directions.

```math
c_t + \alpha \cdot r_{b(t)} \leq P
```

```math
d_t + \alpha \cdot r_{b(t)} \leq P
```

Energy: the storage level keeps a distance to empty and to full. The condition holds at the start and at the end of every step.

```math
h \cdot r_{b(t)} \leq L_{t-1} \leq E - h \cdot r_{b(t)}
```

```math
h \cdot r_{b(t)} \leq L_t \leq E - h \cdot r_{b(t)}
```

**Assumptions**

- The energy and the wear of FCR activations are neglected
- All prices are known in advance, although the FCR auction takes place before the day-ahead auction
- The battery is small compared with the market and does not change the prices
