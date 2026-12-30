from policyengine_us.model_api import *


class me_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Maine TANF resources eligible"
    definition_period = MONTH
    reference = (
        "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=2",
        "https://www1.maine.gov/dhhs/about/rulemaking/10-144-cmr-ch-331-public-assistance-manual-temporary-assistance-needy-families-tanf-tanf-rule-118-2024-06",
        "https://legislature.maine.gov/legis/ofpr/appropriations_committee/materials/DHHS_supp_budget/DHHS_responses_to_questions_1_3_12.pdf#page=101",
    )
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.me.dhhs.tanf
        year = period.this_year
        cash = spm_unit("spm_unit_cash_assets", year).astype(float)
        lump_sum = "me_tanf_workers_compensation_lump_sum"
        if has_input_for_period(spm_unit.simulation, lump_sum, period):
            cash = cash + spm_unit.sum(max_(spm_unit.members(lump_sum, period), 0))
        # Property that is rented out, for sale or out of reach doesn't count.
        # household_other_real_estate_equity can't tell, so without an entry for
        # the family (-1) no real estate counts.
        equity = spm_unit("me_tanf_countable_real_estate_equity", year)
        countable_resources = round_(cash + max_(equity, 0), 2)
        return countable_resources <= p.resource_limit
