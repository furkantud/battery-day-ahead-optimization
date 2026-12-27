import pandas as pd


def optimise_days(model, df, params):
    """Solve the model for every day and return the dispatch of the whole period."""
    days = []
    for day, df_day in df.groupby(df.index.date):
        m = model.build_model(df_day, params)
        model.solve_model(m)
        days.append(model.get_dispatch(m, df_day))
    return pd.concat(days)


def summarise(dispatch, params):
    """Return the key figures of a dispatch."""
    dt = params["step_hours"]
    revenue = (dispatch["da_price_eur_mwh"] * (dispatch["discharge_mw"] - dispatch["charge_mw"]) * dt).sum()
    discharged = dispatch["discharge_mw"].sum() * dt
    # The wear is priced the same way for every model, also for the models that do not know it
    wear = discharged * params["wear_cost"]
    # The FCR price is paid once per block, so only the first quarter-hour of every block counts
    fcr_revenue = 0
    fcr_mean = 0
    if "fcr_mw" in dispatch:
        blocks = dispatch.groupby([dispatch.index.date, dispatch.index.hour // 4]).first()
        fcr_revenue = (blocks["fcr_price_eur_mw"] * blocks["fcr_mw"]).sum()
        fcr_mean = blocks["fcr_mw"].mean()
    days = len(set(dispatch.index.date))
    both = (dispatch["charge_mw"] > 0.001) & (dispatch["discharge_mw"] > 0.001)
    return {
        "da_revenue_eur": round(float(revenue)),
        "fcr_revenue_eur": round(float(fcr_revenue)),
        "wear_cost_eur": round(float(wear)),
        "margin_eur": round(float(revenue + fcr_revenue - wear)),
        "discharged_mwh": round(float(discharged)),
        "cycles_per_day": round(float(discharged) / params["energy_max"] / days, 2),
        "fcr_mean_mw": round(float(fcr_mean), 2),
        "steps_charge_and_discharge": int(both.sum()),
    }
