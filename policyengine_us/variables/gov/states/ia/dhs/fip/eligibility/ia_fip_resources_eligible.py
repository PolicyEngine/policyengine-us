from policyengine_us.model_api import *


class ia_fip_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Iowa FIP resources eligible"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/rule/441.41.26.pdf",
        "https://www.legis.iowa.gov/docs/iac/chapter/01-14-1998.441.41.pdf#page=20",
    )

    def formula_1998_01_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip.resources
        current_recipient = spm_unit("is_tanf_enrolled", period)
        prior_month_recipient = spm_unit.any(
            spm_unit.members("ia_fip_is_recipient", period.offset(-1))
        )
        limit = where(
            current_recipient | prior_month_recipient,
            p.recipient_limit,
            p.applicant_limit,
        )
        cash_assets = max_(spm_unit("spm_unit_cash_assets", period.this_year), 0)
        available_equity = spm_unit.members(
            "ia_fip_available_real_estate_equity", period
        )
        exempt_equity = spm_unit.members("ia_fip_exempt_real_estate_equity", period)
        countable_equity = spm_unit.sum(
            max_(available_equity - max_(exempt_equity, 0), 0)
        )
        # Compare balances at cent precision.
        return np.round(cash_assets + countable_equity, 2) <= limit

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
