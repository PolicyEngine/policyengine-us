from policyengine_us.model_api import *


class ia_fip_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Iowa FIP resources eligible"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=16"
    )

    def formula_2025_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip.resources
        current_recipient = spm_unit("is_tanf_enrolled", period)
        # Use the Iowa household's TANF enrollment as FIP receipt history.
        prior_month_recipient = spm_unit("is_tanf_enrolled", period.offset(-1))
        limit = where(
            current_recipient | prior_month_recipient,
            p.recipient_limit,
            p.applicant_limit,
        )
        cash_assets = spm_unit("spm_unit_cash_assets", period.this_year)
        # Use other real estate equity for available, nonexempt property.
        real_estate_equity = spm_unit.household(
            "household_other_real_estate_equity", period.this_year
        )
        return cash_assets + max_(real_estate_equity, 0) <= limit

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip.resources
        current_recipient = spm_unit("is_tanf_enrolled", period)
        limit = where(
            current_recipient,
            p.recipient_limit,
            p.applicant_limit,
        )
        resources = spm_unit("spm_unit_cash_assets", period.this_year)
        return resources <= limit
