from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_assistance_group_member import (
    assistance_group_size,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_countable_income import (
    annual_countable_income,
    monthly_income_and_override,
)
from policyengine_core.periods import instant
from policyengine_us.variables.gov.states.nh.dhhs.ccap.nh_ccap_cost_share import (
    nh_ccap_table_date,
)
from policyengine_us.variables.gov.hhs.hhs_smi import smi


def prior_income_test(spm_unit, period, income, rate):
    return income <= spm_unit("hhs_smi", period) * rate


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
        income_test = prior_income_test(
            spm_unit, period, countable_income, p.income_limit_smi_rate
        )
        # He-C 6910.06(a)(1): TANF recipients automatically qualify
        tanf_eligible = spm_unit("is_tanf_enrolled", period)
        return income_test | tanf_eligible

    def formula_2024(spm_unit, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.ccap
        countable_income, supplied = monthly_income_and_override(
            spm_unit, period, parameters
        )
        # He-C 6910.06(b): gross income <= 85% SMI
        size = assistance_group_size(spm_unit, period.this_year)
        state = spm_unit.household("state_code_str", period.this_year)
        table_date = nh_ccap_table_date(period, p.cost_share.fpg_lag_months)
        # The January 2024 expansion already used the FY 2024 median.
        smi_date = max(table_date, instant("2024-01-01"))
        annual_smi = smi(size, state, smi_date, parameters)
        annual_limit = annual_smi * p.income.income_limit_smi_rate
        monthly_limit = (annual_limit / MONTHS_IN_YEAR).astype(countable_income.dtype)
        income_test = countable_income <= monthly_limit
        tied = (countable_income == monthly_limit) & ~supplied
        if tied.any():
            annual, precise = annual_countable_income(spm_unit, period, parameters)
            # Preserve inclusive monthly equality if any source lost cents.
            income_test = where(
                tied & precise, annual <= np.round(annual_limit, 6), income_test
            )
        fallback = ~supplied & spm_unit(
            "nh_ccap_student_earnings_unsettled", period.this_year
        )
        if fallback.any():
            prior = prior_income_test(
                spm_unit, period, countable_income, p.income.income_limit_smi_rate
            )
            income_test = where(fallback, prior, income_test)
        # He-C 6910.06(a)(1): TANF recipients automatically qualify
        tanf_eligible = spm_unit("is_tanf_enrolled", period)
        return income_test | tanf_eligible
