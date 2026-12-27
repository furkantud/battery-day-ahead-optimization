import pyomo.environ as pyo


def build_model(df, params):
    """Linear model for one day: the battery buys and sells power at the day-ahead price."""
    steps = list(range(len(df)))
    price = df["da_price_eur_mwh"].tolist()

    # The round-trip efficiency is split equally between charging and discharging
    eta = params["round_trip_efficiency"] ** 0.5
    dt = params["step_hours"]
    level_start = params["level_start_share"] * params["energy_max"]

    m = pyo.ConcreteModel()
    m.T = pyo.Set(initialize=steps)

    # Variables: charge and discharge at the grid in MW, storage level in MWh at the end of the step
    m.charge = pyo.Var(m.T, bounds=(0, params["power_max"]))
    m.discharge = pyo.Var(m.T, bounds=(0, params["power_max"]))
    m.level = pyo.Var(m.T, bounds=(0, params["energy_max"]))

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

    # Objective: revenue from selling power minus cost of buying power
    def revenue_rule(m):
        return sum(price[t] * (m.discharge[t] - m.charge[t]) * dt for t in m.T)

    m.revenue = pyo.Objective(rule=revenue_rule, sense=pyo.maximize)

    return m


def solve_model(m):
    """Solve the model with HiGHS and return the solver result."""
    result = pyo.SolverFactory("appsi_highs").solve(m)
    return result


def get_dispatch(m, df):
    """Return charge, discharge and storage level as a table with the same time index as df."""
    dispatch = df[["da_price_eur_mwh"]].copy()
    dispatch["charge_mw"] = [pyo.value(m.charge[t]) for t in m.T]
    dispatch["discharge_mw"] = [pyo.value(m.discharge[t]) for t in m.T]
    dispatch["level_mwh"] = [pyo.value(m.level[t]) for t in m.T]
    return dispatch
