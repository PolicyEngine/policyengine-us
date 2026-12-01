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
        "https://www.mass.gov/doc/ma-eec-ccdf-state-plan-fy-2022-2024-amend-4/download#page=62",
        "https://www.mass.gov/doc/ma-eec-ccdf-state-plan-ffy-2025-2027-amend-1/download#page=32",
        # PDF pages 12-13
        "https://www.mass.gov/doc/child-care-financial-assistance-regulations-606-cmr-1000/download#page=12",
    )

    def formula(spm_unit, period, parameters):
        countable_income, smi_rate, homeless_exempt = _income_test_inputs(
            spm_unit, period, parameters
        )
        monthly_smi = spm_unit("hhs_smi", period)
        return (countable_income <= monthly_smi * smi_rate) | homeless_exempt

    def formula_2023_10_01(spm_unit, period, parameters):
        countable_income, smi_rate, homeless_exempt = _income_test_inputs(
            spm_unit, period, parameters
        )
        size = spm_unit("spm_unit_size", period.this_year)
        state = spm_unit.household("state_code_str", period.this_year)
        monthly_smi = smi(size, state, period, parameters) / MONTHS_IN_YEAR
        income_limit = monthly_smi * smi_rate

        income_cents = np.rint(countable_income.astype(np.float64) * 100)
        limit_cents = np.rint(income_limit * 100)
        # Converting annual income to a monthly float can put an equal amount
        # one representable value above the limit and across a cent boundary.
        limit_at_income_precision = income_limit.astype(countable_income.dtype)
        within_float_precision = countable_income <= np.nextafter(
            limit_at_income_precision, np.inf
        )
        return (income_cents <= limit_cents) | within_float_precision | homeless_exempt


def _income_test_inputs(spm_unit, period, parameters):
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
    is_homeless = spm_unit.household("is_homeless", period.this_year)
    homeless_exempt = p.homeless_exemption_in_effect & is_homeless

    return countable_income, smi_rate, homeless_exempt
