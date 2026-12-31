from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.ma.eec.ccfa.ma_ccfa_countable_income import (
    own_countable_income,
)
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
        "An input counts to the cent. "
        "From October 2021, a limit based on an estimate or an input is rounded "
        "to the nearest whole dollar in steps: the size-adjusted annual median "
        "(estimates only), then the annual limit, then the monthly limit. That "
        "rounding is this model's choice, after the EEC tables, which are in "
        "whole dollars."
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
        year = period.this_year
        size = spm_unit("ma_ccfa_family_size_in_month", period)
        state = spm_unit.household("state_code_str", year)
        entered_smi, is_entered = reported_amount(spm_unit, "hhs_smi", year)
        annual_smi = where(
            is_entered, entered_smi, smi(size, state, period, parameters)
        )
        monthly_smi = annual_smi / MONTHS_IN_YEAR
        return (countable_income <= monthly_smi * smi_rate) | homeless_exempt

    def formula_2021_10_01(spm_unit, period, parameters):
        countable_income, smi_rate, homeless_exempt = _income_test_inputs(
            spm_unit, period, parameters
        )
        year = period.this_year
        size = spm_unit("ma_ccfa_family_size_in_month", period)
        state = spm_unit.household("state_code_str", year)
        # Only the family that enters hhs_smi uses it, including an entered
        # zero. Every other family uses the table or the HHS estimate.
        entered_smi, is_entered = reported_amount(spm_unit, "hhs_smi", year)
        estimated_smi = smi(size, state, period, parameters)
        # EEC publishes its limits in whole dollars, and no source we found says
        # how to round one that the model works out itself. Rounding the annual
        # median, the annual limit and the monthly limit in turn is this model's
        # choice. It reproduces 91 of the 92 published amounts. An entered
        # median counts to the cent, so it skips the first step.
        annual_smi = where(
            is_entered,
            np.round(entered_smi, 2),
            _round_to_dollar(estimated_smi),
        )
        annual_limit = _round_to_dollar(annual_smi * smi_rate)
        calculated_limit = _round_to_dollar(annual_limit / MONTHS_IN_YEAR)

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
        # it. Half a cent allows for that and normally still turns away income
        # that is one cent a month over. With six or more income sources, the
        # stored total can be off by up to a cent, so either result can flip.
        at_or_below_limit = countable_income.astype(np.float64) <= income_limit + 0.005
        return at_or_below_limit | homeless_exempt


def _round_to_dollar(amount):
    # Round to the nearest whole dollar, with 50 cents rounded up. Rounding to
    # eight decimals first only removes binary noise. An amount in cents times
    # a rate in whole percent has at most four decimals, so it can't be lifted.
    return np.floor(np.round(amount, 8) + 0.5)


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
    countable_income = own_countable_income(spm_unit, period, parameters)
    is_homeless = spm_unit.household("is_homeless", period.this_year)
    homeless_exempt = p.homeless_exemption_in_effect & is_homeless

    return countable_income, smi_rate, homeless_exempt
