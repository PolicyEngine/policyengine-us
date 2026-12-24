from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.md.msde.ccs.md_ccs_countable_income import (
    reported_amount,
)


class ma_ccfa_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Income eligible for Massachusetts Child Care Financial Assistance (CCFA)"
    defined_for = StateCode.MA
    documentation = (
        "Uses the published EEC monthly limits from October 2021 where available. "
        "Uses HHS estimates where published limits are unavailable. "
        "An explicit annual HHS SMI input takes precedence. "
        "From October 2021, rounds a limit based on an estimate or an input to "
        "the nearest whole dollar. That rounding is this model's choice, after "
        "the EEC tables, which are in whole dollars."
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
        year = period.this_year
        size = spm_unit("spm_unit_size", year)
        state = spm_unit.household("state_code_str", year)
        # Only the family that enters hhs_smi uses it, including an entered
        # zero. Every other family uses the table or the HHS estimate.
        entered_smi, is_entered = reported_amount(spm_unit, "hhs_smi", year)
        estimated_smi = smi(size, state, period, parameters)
        annual_smi = where(is_entered, entered_smi, estimated_smi)
        # EEC publishes its limits in whole dollars, and no source we found says
        # how to round one that the model works out itself. Rounding it to the
        # nearest whole dollar, with 50 cents rounded up, is this model's
        # choice, after EEC's tables. Rounding to a millionth of a dollar first
        # removes binary noise, so exactly 50 cents always rounds up.
        unrounded_limit = annual_smi * smi_rate / MONTHS_IN_YEAR
        calculated_limit = np.floor(np.round(unrounded_limit, 6) + 0.5)

        table_size = where((size >= 1) & (size <= 12), size, 0)
        p = parameters(period).gov.states.ma.eec.ccfa.income.monthly_limit
        published_limit = np.select(
            [smi_rate == 0.50, smi_rate == 0.85],
            [p.half_smi[table_size], p.eighty_five_percent_smi[table_size]],
        )
        use_table = ~is_entered & (published_limit > 0)
        income_limit = where(use_table, published_limit, calculated_limit)

        # Every limit is a whole number of dollars. Core stores income as
        # float32, so income at the limit can land a fraction of a cent over
        # it. Half a cent allows for that and still turns away income that is
        # one cent a month over.
        at_or_below_limit = countable_income.astype(np.float64) <= income_limit + 0.005
        return at_or_below_limit | homeless_exempt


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
