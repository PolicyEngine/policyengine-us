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
        countable_resources = spm_unit("spm_unit_cash_assets", period.this_year)
        return countable_resources <= p.resource_limit

    def formula_2023_10_25(spm_unit, period, parameters):
        p = parameters(period).gov.states.me.dhhs.tanf
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year).astype(float)
        # The household input gives aggregate non-homestead equity without
        # parcel-level accessibility, income production, or sale status.
        real_estate_equity = spm_unit.household(
            "household_other_real_estate_equity", period.this_year
        )
        countable_resources = round_(cash_assets + real_estate_equity, 2)
        return countable_resources <= p.resource_limit
