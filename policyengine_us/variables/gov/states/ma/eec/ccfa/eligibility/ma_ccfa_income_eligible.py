from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class ma_ccfa_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Income eligible for Massachusetts Child Care Financial Assistance (CCFA)"
    defined_for = StateCode.MA
    documentation = (
        "Uses the published EEC monthly limits from October 2021 where available. "
        "Uses HHS estimates where published limits are unavailable. "
        "An explicit annual HHS SMI input takes precedence."
    )
    reference = (
        "https://www.mass.gov/doc/eecs-financial-assistance-policy-guide-february-1-2022/download#page=36",
        "https://www.mass.gov/doc/eec-policy-advisory-field-operations-2023-4-child-care-financial-assistance/download#page=2",
        # PDF pages 12-13
        "https://www.mass.gov/doc/child-care-financial-assistance-regulations-606-cmr-1000/download#page=12",
    )

    def formula(spm_unit, period, parameters):
        countable_income, smi_rate, homeless_exempt = _income_test_inputs(
            spm_unit, period, parameters
        )
        monthly_smi = spm_unit("hhs_smi", period)
        return (countable_income <= monthly_smi * smi_rate) | homeless_exempt

    def formula_2021_10_01(spm_unit, period, parameters):
        countable_income, smi_rate, homeless_exempt = _income_test_inputs(
            spm_unit, period, parameters
        )
        # Track the annual variable so branch input changes invalidate this result.
        monthly_smi_from_annual = spm_unit("hhs_smi", period)
        if has_input_for_period(spm_unit.simulation, "hhs_smi", period.this_year):
            income_limit = monthly_smi_from_annual * smi_rate
            return (countable_income <= income_limit) | homeless_exempt

        size = spm_unit("spm_unit_size", period.this_year)
        table_size = where((size >= 1) & (size <= 12), size, 0)
        p = parameters(period).gov.states.ma.eec.ccfa.income.monthly_limit
        published_limit = np.select(
            [smi_rate == 0.50, smi_rate == 0.85],
            [p.half_smi[table_size], p.eighty_five_percent_smi[table_size]],
        )

        state = spm_unit.household("state_code_str", period.this_year)
        monthly_smi = smi(size, state, period, parameters) / MONTHS_IN_YEAR
        estimated_limit = monthly_smi * smi_rate
        meets_limit = where(
            published_limit > 0,
            countable_income <= published_limit,
            _meets_estimated_limit(countable_income, estimated_limit),
        )
        return meets_limit | homeless_exempt


def _meets_estimated_limit(countable_income, income_limit):
    income_cents = np.rint(countable_income.astype(np.float64) * 100)
    limit_cents = np.rint(income_limit * 100)
    # Converting annual income to a monthly float can move an equal amount
    # one representable value above the estimated limit.
    limit_at_income_precision = income_limit.astype(countable_income.dtype)
    return (income_cents <= limit_cents) | (
        countable_income <= np.nextafter(limit_at_income_precision, np.inf)
    )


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
