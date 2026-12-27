from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_earned_income_person import (
    counted_earned_sources,
)
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    KEEP_CENTS,
    is_calculated,
    round_snap_amount,
    snap_rounding,
)


def counted_earned_income(spm_unit, period, parameters, share, rounding):
    """Monthly earned income at each member's counted `share`."""
    person = spm_unit.members
    person_total = person("snap_earned_income_person", period)
    by_person = person_total * share
    # Self-employment income net of the expense deduction is computed
    # at the SPM unit level; attribute it to members in proportion to
    # their gross self-employment income. Gross amounts are floored at
    # zero per enterprise, so the attribution ratio is bounded to
    # [0, 1]. Non-countable earners remain in the attribution base, so
    # their shares are dropped rather than reattributed to countable
    # earners.
    countable = person("snap_countable_earner", period)
    gross_self_employment = person("snap_gross_self_employment_income_person", period)
    unit_gross = spm_unit.sum(gross_self_employment)
    unit_net = spm_unit("snap_self_employment_income_after_expense_deduction", period)
    counted_weight = spm_unit.sum(gross_self_employment * countable * share)
    counted_self_employment = (
        unit_net * counted_weight / where(unit_gross > 0, unit_gross, 1)
    )
    each_income = rounding.each_income
    person_each_income = spm_unit.project(each_income)
    # Where each amount rounds, each member's part of self-employment income does.
    counted_by_person = (
        spm_unit.project(unit_net / where(unit_gross > 0, unit_gross, 1))
        * gross_self_employment
        * countable
        * share
    )
    counted_self_employment = where(
        each_income == KEEP_CENTS,
        counted_self_employment,
        spm_unit.sum(round_snap_amount(counted_by_person, person_each_income)),
    )
    if np.any(each_income != KEEP_CENTS):
        # A person with income from more than one earned source, whose total
        # is within half a cent of the sum of the sources, has each source
        # rounded by itself, and the rounded amounts add up. Any other total,
        # from one source or entered directly, rounds once, as one amount.
        counted = counted_earned_sources(person, period, parameters)
        calculated_total = sum(counted.values())
        rounded_sources = 0
        sources_with_income = 0
        for amount in counted.values():
            amount = amount * share
            rounded_sources = rounded_sources + round_snap_amount(
                amount, person_each_income
            )
            sources_with_income = sources_with_income + (amount != 0)
        rounds_each = (
            (person_each_income != KEEP_CENTS)
            & is_calculated(person_total, calculated_total)
            & (sources_with_income > 1)
        )
        by_person = round_snap_amount(
            where(rounds_each, rounded_sources, by_person), person_each_income
        )
    total = spm_unit.sum(by_person) + counted_self_employment
    return max_(round_snap_amount(total, rounding.amount), 0)


class snap_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP earned income"
    documentation = "Earned income for calculating the SNAP earned income deduction"
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        share = spm_unit.members("snap_income_counted_share", period)
        rounding = snap_rounding(spm_unit, period, parameters)
        return counted_earned_income(spm_unit, period, parameters, share, rounding)
