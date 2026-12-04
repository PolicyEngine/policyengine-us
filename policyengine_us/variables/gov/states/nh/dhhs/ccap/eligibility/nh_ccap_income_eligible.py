from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_countable_income import (
    monthly_income_limit,
)


class nh_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Income eligible for New Hampshire Child Care Scholarship Program"
    definition_period = MONTH
    defined_for = StateCode.NH
    reference = "https://gc.nh.gov/rules/state_agencies/he-c6900.html"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.ccap.income
        countable_income = spm_unit("nh_ccap_countable_income", period)
        # He-C 6910.06(b): gross income <= 85% SMI
        size = spm_unit("spm_unit_size", period.this_year)
        state = spm_unit.household("state_code_str", period.this_year)
        annual_smi = smi(size, state, period, parameters)
        income_limit = monthly_income_limit(
            annual_smi * p.income_limit_smi_rate, countable_income.dtype
        )
        income_test = countable_income <= income_limit
        # He-C 6910.06(a)(1): TANF recipients automatically qualify
        tanf_eligible = spm_unit("is_tanf_enrolled", period)
        return income_test | tanf_eligible
