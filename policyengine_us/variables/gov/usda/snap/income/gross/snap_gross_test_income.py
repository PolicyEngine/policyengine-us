from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.deductions.snap_countable_child_support_expense import (
    counted_child_support_expense,
)
from policyengine_us.variables.gov.usda.snap.income.snap_earned_income import (
    counted_earned_income,
)
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    KEEP_CENTS,
    keep_cents,
    round_snap_amount,
    snap_rounding,
)
from policyengine_us.variables.gov.usda.snap.income.snap_unearned_income import (
    counted_unearned_income,
)


class snap_gross_test_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP gross income for the gross income test"
    documentation = (
        "Gross income compared with the gross income limits: income as the "
        "state rounds it, or actual income if that is lower."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#c",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(3)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        # Certain states count the full income of certain ineligible aliens
        # under the gross income test while prorating it under the net
        # income test. This mirrors the composition of snap_gross_income
        # (snap_earned_income + snap_unearned_income
        # - snap_child_support_gross_income_deduction) with the full-count
        # share substituted for these aliens' income counted share.
        person = spm_unit.members
        full_count = person("is_snap_gross_test_full_income_count_alien", period)
        share = where(full_count, 1, person("snap_income_counted_share", period))
        # Count these aliens' child support payments in full as well, in
        # states that exclude child support from gross income
        # (7 CFR 273.9(c)(17)).
        state = spm_unit.household("state_code_str", period)
        excludes_child_support = parameters(
            period
        ).gov.usda.snap.income.deductions.child_support[state]

        def full_count_income(rounding):
            return (
                counted_earned_income(spm_unit, period, share, rounding)
                + counted_unearned_income(spm_unit, period, parameters, share, rounding)
                - excludes_child_support
                * counted_child_support_expense(spm_unit, period, share, rounding)
            )

        rounding = snap_rounding(spm_unit, period, parameters)
        rounded = full_count_income(rounding)
        # Households without full-count aliens use snap_gross_income itself
        # so both tests read an identical income concept.
        gross_income = where(
            spm_unit.any(full_count), rounded, spm_unit("snap_gross_income", period)
        )
        # 7 USC 2014(c) bars a household whose income exceeds the limit. One
        # whose actual income is at the limit doesn't, though rounding two of
        # its amounts up can add a dollar. A limit of 200 percent of the
        # guideline can end in part of a cent, so income isn't rounded up to a
        # cent either.
        with_cents = full_count_income(keep_cents(rounding))
        actual = min_(with_cents, np.round(with_cents, 2))
        rounds = rounding.amount != KEEP_CENTS
        tested = gross_income - rounds * max_(rounded - actual, 0)
        # A state can keep cents and still ignore an excess of under a dollar.
        return round_snap_amount(tested, rounding.gross_limit)
