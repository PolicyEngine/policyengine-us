from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class tx_ccs_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Texas CCS income eligible"
    definition_period = MONTH
    reference = (
        "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=24",
        "https://www.twc.texas.gov/sites/default/files/wf/policy-letter/wd/15-26-twc.pdf#page=2",
    )
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.tx.twc.ccs
        # Get monthly countable income
        monthly_income = spm_unit("tx_ccs_countable_income", period)
        # Calculate monthly SMI limit
        monthly_smi = spm_unit("hhs_smi", period)
        income_limit = monthly_smi * p.income.smi_rate
        return monthly_income <= income_limit

    def formula_2026_10(spm_unit, period, parameters):
        p = parameters(period).gov.states.tx.twc.ccs.income
        monthly_income = spm_unit("tx_ccs_countable_income", period)
        size = spm_unit("spm_unit_size", period.this_year)
        state = spm_unit.household("state_code_str", period)
        monthly_smi = smi(size, state, period, parameters) / MONTHS_IN_YEAR
        published_limit = p.published_monthly_income_limit.calc(size)
        income_limit = where(
            published_limit > 0, published_limit, monthly_smi * p.smi_rate
        )
        return monthly_income <= income_limit
