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
        reported_equity = spm_unit("me_tanf_countable_real_estate_equity", year)
        household_equity = spm_unit.household(
            "household_other_real_estate_equity", year
        )
        is_only_unit = spm_unit.nb_persons() == spm_unit.household.nb_persons()
        fallback_equity = where(is_only_unit, household_equity, 0)
        equity = where(reported_equity == -1, fallback_equity, reported_equity)
        countable_resources = round_(cash + max_(equity, 0), 2)
        return countable_resources <= p.resource_limit
