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
        # vehicle count and positive equity imply one vehicle. In shared
        # housing the household's count can include other units' vehicles, so
        # a unit's total counts as one vehicle.
        count = spm_unit.household("household_vehicles_owned", year)
        count = where(whole_household, max_(count, 1), 1)
        selected = where(selected >= 0, selected, vehicles / count)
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
    """Use an entered equity that isn't zero. Otherwise use value less debt."""
    household = spm_unit.household
    equity = household(f"household_{asset}_equity", year).astype(np.float64)
    value = household(f"household_{asset}_value", year).astype(np.float64)
    debt = household(f"household_{asset}_debt", year).astype(np.float64)
    estimate = np.round(value, 2) - np.round(debt, 2)
    return max_(where(equity != 0, equity, estimate), 0)
