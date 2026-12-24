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
        whole_household = spm_unit.nb_persons() == spm_unit.household.nb_persons()

        # A household balance alone cannot establish ownership in shared housing.
        vehicles = spm_unit("tn_ff_reported_vehicle_equity", year)
        vehicles = where(
            vehicles >= 0,
            vehicles,
            where(whole_household, _equity(spm_unit, year, "vehicles"), 0),
        )
        selected = spm_unit("tn_ff_reported_selected_vehicle_equity", year)
        # With aggregate data, estimate one vehicle's share. An omitted
        # vehicle count and positive equity imply one vehicle.
        count = spm_unit.household("household_vehicles_owned", year)
        selected = where(selected >= 0, selected, vehicles / max_(count, 1))
        exemption = min_(selected, p.vehicle_exemption)

        property_equity = spm_unit("tn_ff_reported_nonexempt_real_estate_equity", year)
        # Treat rental and other real estate as separate holdings unless
        # the unit reports a combined amount after exclusions.
        household_property = _equity(spm_unit, year, "other_real_estate") + _equity(
            spm_unit, year, "rental_property"
        )
        property_equity = where(
            property_equity >= 0,
            property_equity,
            where(whole_household, household_property, 0),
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
