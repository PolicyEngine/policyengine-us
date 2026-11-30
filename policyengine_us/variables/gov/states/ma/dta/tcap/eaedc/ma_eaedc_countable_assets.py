from policyengine_us.model_api import *


class ma_eaedc_countable_assets(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC countable assets"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.MA
    # PDF pages 4, 8-9, 11
    reference = "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/olg%20docs/regulations/tcap/704.pdf#page=4"

    def formula(spm_unit, period, parameters):
        sources = parameters(period).gov.states.ma.dta.tcap.eaedc.assets.sources
        other_assets = add(spm_unit, period, sources)
        arrangement = spm_unit("ma_eaedc_living_arrangement", period)
        reported_equity = spm_unit("ma_eaedc_reported_non_home_equity", period)
        other_equity = spm_unit.household("household_other_real_estate_equity", period)
        rental_equity = spm_unit.household("household_rental_property_equity", period)
        # Household totals cannot identify owners across filing units.
        whole_household = spm_unit.nb_persons() == spm_unit.household.nb_persons()
        household_equity = where(
            whole_household, max_(other_equity, 0) + max_(rental_equity, 0), 0
        )
        non_home_equity = where(reported_equity >= 0, reported_equity, household_equity)
        return other_assets + where(
            arrangement == arrangement.possible_values.E, non_home_equity, 0
        )
