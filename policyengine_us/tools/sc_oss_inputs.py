"""Preserve the timing and ownership of inputs used by the SC OSS resource test."""

from policyengine_core.periods import MONTH, period

SC_OSS_ASSET_INPUTS = {
    "bank_account_assets": "sc_ssi_state_supplement_bank_balance",
    "stock_assets": "sc_ssi_state_supplement_stock_value",
    "bond_assets": "sc_ssi_state_supplement_bond_value",
    "second_residence_value": "sc_ssi_state_supplement_second_home_value",
}
MISSING_SC_OSS_BALANCE = -1e30
SC_OSS_QUARTERS = "sc_ssi_state_supplement_credited_quarters"
SSI_QUARTERS = "ssi_qualifying_quarters_earnings"


def _monthly_balances(values, default_period):
    if not isinstance(values, dict):
        values = {default_period: values}
    balances = {}
    for date, amount in values.items():
        if date is None or amount is None:
            continue
        try:
            date = period(str(date))
        except ValueError:
            # Leave invalid source input for the situation builder to report.
            continue
        if date.size == 1:
            balances[date] = amount

    years = {date.this_year for date in balances if date.unit == MONTH}
    snapshots = {}
    for year in sorted(years):
        balance = balances.get(year, 0)
        for month in year.get_subperiods(MONTH):
            balance = balances.get(month, balance)
            snapshots[str(month)] = balance
    return snapshots


def _preserve_person_inputs(inputs, default_period):
    if not isinstance(inputs, dict):
        return inputs
    preserved = {}
    for source, target in SC_OSS_ASSET_INPUTS.items():
        if source in inputs and target not in inputs:
            snapshots = _monthly_balances(inputs[source], default_period)
            if snapshots:
                preserved[target] = snapshots
    if SSI_QUARTERS in inputs and SC_OSS_QUARTERS not in inputs:
        preserved[SC_OSS_QUARTERS] = inputs[SSI_QUARTERS]
    return {**inputs, **preserved} if preserved else inputs


def preserve_sc_oss_inputs(situation, default_period):
    # Core's annual stock inputs keep one array per year. Keep dated OSS
    # snapshots alongside that array and preserve the quarter count before
    # the builder fills any omitted person's federal input with 40.
    if isinstance(situation.get("people"), dict):
        people = {
            name: _preserve_person_inputs(inputs, default_period)
            for name, inputs in situation["people"].items()
        }
        return {**situation, "people": people}
    if "person" in situation:
        return {
            **situation,
            "person": _preserve_person_inputs(situation["person"], default_period),
        }
    return _preserve_person_inputs(situation, default_period)
