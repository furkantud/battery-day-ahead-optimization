import pyomo.environ as pyo


def build_model(df, params):
    """Mixed-integer model with FCR for one day: like the MILP model, plus the choice of how much
    power is reserved for frequency containment reserve (FCR) in every 4-hour block."""
    steps = list(range(len(df)))
    price = df["da_price_eur_mwh"].tolist()

    # Every step belongs to one of the six 4-hour blocks of the day
    block = (df.index.hour // 4).tolist()
    fcr_price = df["fcr_price_eur_mw"].groupby(df.index.hour // 4).first().to_dict()

    # The round-trip efficiency is split equally between charging and discharging
    eta = params["round_trip_efficiency"] ** 0.5
    dt = params["step_hours"]
    level_start = params["level_start_share"] * params["energy_max"]

    m = pyo.ConcreteModel()
    m.T = pyo.Set(initialize=steps)
    m.B = pyo.Set(initialize=sorted(fcr_price))

    # Variables: charge and discharge at the grid in MW, storage level in MWh at the end of the step
    m.charge = pyo.Var(m.T, bounds=(0, params["power_max"]))
    m.discharge = pyo.Var(m.T, bounds=(0, params["power_max"]))
    m.level = pyo.Var(m.T, bounds=(0, params["energy_max"]))

    # Variable: 1 = the battery may charge, 0 = the battery may discharge
    m.is_charging = pyo.Var(m.T, domain=pyo.Binary)

    # Variable: power reserved for FCR in every block, offered in whole MW
    m.fcr = pyo.Var(m.B, domain=pyo.NonNegativeIntegers)

    # Constraints: the battery either charges or discharges in one step
    def charge_max_rule(m, t):
        return m.charge[t] <= params["power_max"] * m.is_charging[t]

    m.charge_max = pyo.Constraint(m.T, rule=charge_max_rule)

    def discharge_max_rule(m, t):
        return m.discharge[t] <= params["power_max"] * (1 - m.is_charging[t])

    m.discharge_max = pyo.Constraint(m.T, rule=discharge_max_rule)

    # Constraints: the power reserved for FCR is not available for the day-ahead market, in both directions
    def charge_fcr_rule(m, t):
        return m.charge[t] + params["fcr_power_factor"] * m.fcr[block[t]] <= params["power_max"]

    m.charge_fcr = pyo.Constraint(m.T, rule=charge_fcr_rule)

    def discharge_fcr_rule(m, t):
        return m.discharge[t] + params["fcr_power_factor"] * m.fcr[block[t]] <= params["power_max"]

    m.discharge_fcr = pyo.Constraint(m.T, rule=discharge_fcr_rule)

    # Constraints: energy for FCR is kept free at the bottom and at the top of the storage,
    # at the start and at the end of every step
    def level_at(m, t):
        return level_start if t < 0 else m.level[t]

    def level_min_rule(m, t, s):
        return level_at(m, t - s) >= params["fcr_energy_hours"] * m.fcr[block[t]]

    m.level_min = pyo.Constraint(m.T, [0, 1], rule=level_min_rule)

    def level_max_rule(m, t, s):
        return level_at(m, t - s) <= params["energy_max"] - params["fcr_energy_hours"] * m.fcr[block[t]]

    m.level_max = pyo.Constraint(m.T, [0, 1], rule=level_max_rule)

    # Constraint: storage level = level of the step before plus charge minus discharge, both with losses
    def storage_rule(m, t):
        if t == 0:
            previous_level = level_start
        else:
            previous_level = m.level[t - 1]
        return m.level[t] == previous_level + eta * m.charge[t] * dt - m.discharge[t] * dt / eta

    m.storage = pyo.Constraint(m.T, rule=storage_rule)

    # Constraint: the day ends with the same level it started with
    m.storage_end = pyo.Constraint(expr=m.level[steps[-1]] == level_start)

    # Objective: day-ahead revenue minus wear cost plus FCR revenue
    def margin_rule(m):
        total = 0
        for t in m.T:
            total += price[t] * (m.discharge[t] - m.charge[t]) * dt
            total -= params["wear_cost"] * m.discharge[t] * dt
        for b in m.B:
            total += fcr_price[b] * m.fcr[b]
        return total

    m.margin = pyo.Objective(rule=margin_rule, sense=pyo.maximize)

    return m


def solve_model(m):
    """Solve the model with HiGHS and return the solver result."""
    result = pyo.SolverFactory("appsi_highs").solve(m)
    return result


def get_dispatch(m, df):
    """Return charge, discharge, storage level and FCR power as a table with the same time index as df."""
    dispatch = df[["da_price_eur_mwh", "fcr_price_eur_mw"]].copy()
    dispatch["charge_mw"] = [pyo.value(m.charge[t]) for t in m.T]
    dispatch["discharge_mw"] = [pyo.value(m.discharge[t]) for t in m.T]
    dispatch["level_mwh"] = [pyo.value(m.level[t]) for t in m.T]
    dispatch["fcr_mw"] = [pyo.value(m.fcr[b]) for b in df.index.hour // 4]
    return dispatch
