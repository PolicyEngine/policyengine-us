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
        cash_assets = max_(spm_unit("spm_unit_cash_assets", year), 0)
        other = max_(spm_unit.household("household_other_real_estate_equity", year), 0)
        rental = max_(spm_unit.household("household_rental_property_equity", year), 0)
        # Estimate equal shares only when the unit's accessible equity
        # after exclusions is unknown. Count one member per SPM unit.
        units = spm_unit.household.sum(spm_unit.members_position == 0)
        reported = spm_unit("wv_works_countable_real_estate_equity", year)
        equity = where(
            reported >= 0, reported, (other.astype(np.float64) + rental) / units
        )
        countable_resources = cash_assets.astype(np.float64) + equity
        # Compare the total in whole cents because inputs are stored as float32.
        return round_(countable_resources, 2) <= p.limit
