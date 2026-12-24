from policyengine_us.model_api import *


class tn_ff_countable_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "Tennessee Families First countable resources"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    reference = (
        "https://publications.tnsosfiles.com/rules/1240/1240-01/1240-01-50.20210701.pdf#page=2",
        "https://publications.tnsosfiles.com/rules/1240/1240-01/1240-01-50.20210701.pdf#page=6",
    )
    defined_for = StateCode.TN

    def formula_2008_11_01(spm_unit, period, parameters):
        year = period.this_year
        p = parameters(period).gov.states.tn.dhs.ff.resources
        cash = spm_unit("spm_unit_cash_assets", year)
        vehicles = _equity(spm_unit, year, "vehicles")
        exemption = p.vehicle_exemption
        property_equity = _equity(spm_unit, year, "other_real_estate") + _equity(
            spm_unit, year, "rental_property"
        )
        return np.round(cash + max_(vehicles - exemption, 0) + property_equity, 2)


def _equity(spm_unit, year, asset):
    """Prefer a reported stock, including zero, to value less secured debt."""
    simulation = spm_unit.simulation
    name = f"household_{asset}_equity"
    # Read the stock even on the fallback path so a branch override
    # invalidates a cached calculation.
    equity = spm_unit.household(name, year)
    holder = simulation.get_holder(name)
    if any(
        when.start <= year.start
        for when in holder.get_input_periods(simulation.branch_name)
    ):
        return max_(equity.astype(np.float64), 0)
    value = spm_unit.household(f"household_{asset}_value", year)
    debt = spm_unit.household(f"household_{asset}_debt", year)
    return max_(
        np.round(value.astype(np.float64), 2) - np.round(debt.astype(np.float64), 2), 0
    )
