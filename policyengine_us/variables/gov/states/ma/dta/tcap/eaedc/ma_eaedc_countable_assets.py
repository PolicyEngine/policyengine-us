from policyengine_us.model_api import *


class ma_eaedc_countable_assets(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC countable assets"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.MA
    # PDF pages 4, 8
    reference = "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/olg%20docs/regulations/tcap/704.pdf#page=4"
    documentation = "For living arrangement E, household non-home real-estate equity represents the accessible equity owned by members of the EAEDC filing unit."

    def formula(spm_unit, period, parameters):
        sources = parameters(period).gov.states.ma.dta.tcap.eaedc.assets.sources
        other_assets = add(spm_unit, period, sources)
        arrangement = spm_unit("ma_eaedc_living_arrangement", period)
        non_home_equity = spm_unit.household(
            "household_other_real_estate_equity", period
        )
        return other_assets + where(
            arrangement == arrangement.possible_values.E, max_(non_home_equity, 0), 0
        )
