from policyengine_us.model_api import *


class wv_works_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "West Virginia WV Works resources eligible"
    definition_period = MONTH
    reference = (
        # PDF pages 732, 739, 764-767, 789
        "https://bfa.wv.gov/media/40020/download?inline=#page=766",
        # PDF pages 1, 22-26
        "https://www.wvdhhr.org/bcf/policy/imm/IMManualChanges/524/ch11_4.pdf#page=26",
    )
    defined_for = StateCode.WV

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.wv.dhhr.works.resources
        year = period.this_year
        cash_assets = spm_unit("spm_unit_cash_assets", year)
        # The input records equity by household, so each unit counts it in full.
        # Asset accessibility and the six-month good-faith sale exclusion require
        # parcel details. WV WORKS counts income-producing non-homestead property.
        real_estate_equity = spm_unit.household(
            "household_other_real_estate_equity", year
        )
        countable_resources = cash_assets + real_estate_equity
        # Compare the total in whole cents because inputs are stored as float32.
        return round_(countable_resources.astype(np.float64), 2) <= p.limit
