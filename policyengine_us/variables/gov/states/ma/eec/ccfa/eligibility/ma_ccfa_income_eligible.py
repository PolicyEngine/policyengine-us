from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class ma_ccfa_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Income eligible for Massachusetts Child Care Financial Assistance (CCFA)"
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/eecs-financial-assistance-policy-guide-february-1-2022/download#page=36",
        "https://www.mass.gov/doc/eec-policy-advisory-field-operations-2023-4-child-care-financial-assistance/download#page=2",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ma.eec.ccfa.income
        person = spm_unit.members
        eligible_child = person("ma_ccfa_eligible_child", period)
        is_disabled = person("is_disabled", period.this_year)
        has_disabled_child = spm_unit.any(eligible_child & is_disabled)
        initial_smi_rate = where(
            has_disabled_child,
            max_(p.smi_rate.new_applicants, p.smi_rate.disabled_child),
            p.smi_rate.new_applicants,
        )
        is_enrolled = spm_unit("ma_ccfa_enrolled", period)
        smi_rate = where(
            is_enrolled,
            p.smi_rate.redetermination,
            initial_smi_rate,
        )
        countable_income = spm_unit("ma_ccfa_countable_income", period)
        if p.use_fiscal_year_smi:
            fiscal_year_start = period.start.year - (period.start.month < 10)
            size = spm_unit("spm_unit_size", period.this_year)
            state = spm_unit.household("state_code_str", period.this_year)
            annual_smi = smi(size, state, f"{fiscal_year_start}-10-01", parameters)
            # The EEC workbook rounds 100% SMI and the annual limit to
            # whole dollars, then rounds the monthly limit to a dime.
            annual_smi = np.floor(annual_smi + 0.5)
            annual_limit = np.floor(annual_smi * smi_rate + 0.5)
            income_limit = np.floor(annual_limit * 10 / MONTHS_IN_YEAR + 0.5) / 10
            income_limit = income_limit.astype(countable_income.dtype)
        else:
            income_limit = spm_unit("hhs_smi", period) * smi_rate
        meets_income_limit = countable_income <= income_limit
        is_homeless = spm_unit.household("is_homeless", period.this_year)
        homeless_exempt = p.homeless_exemption_in_effect & is_homeless

        return meets_income_limit | homeless_exempt
