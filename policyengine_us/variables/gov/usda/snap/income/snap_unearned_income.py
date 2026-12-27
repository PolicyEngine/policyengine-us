from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    KEEP_CENTS,
    counted_part,
    is_calculated,
    round_snap_amount,
    snap_rounding,
)
from policyengine_us.variables.gov.usda.snap.income.snap_unearned_income_person import (
    calculated_unearned_income,
    excludes_account_interest,
)


def counted_unearned_income(spm_unit, period, parameters, share, rounding):
    """Monthly unearned income at each member's counted `share`."""
    person = spm_unit.members
    p = parameters(period).gov.usda.snap.income.sources
    person_total = person("snap_unearned_income_person", period)
    by_person = person_total * share
    by_unit = add(spm_unit, period, p.unearned_spm_unit)
    each_income = rounding.each_income
    if np.any(each_income != KEEP_CENTS):
        person_each_income = spm_unit.project(each_income)
        # Add up the rounded sources, unless the person's total was entered
        # directly. An entered total rounds once, as one amount.
        calculated_total = calculated_unearned_income(person, period, parameters)
        is_counted_whole = share == 1
        rounded_total = 0
        for source in p.unearned:
            amount = add(person, period, [source])
            if source == "interest_income":
                # Interest that the state excludes isn't in the person's total.
                amount = amount * ~excludes_account_interest(person, period, parameters)
            rounded_total = rounded_total + round_snap_amount(
                counted_part(amount, share, person_each_income),
                person_each_income,
                is_counted_whole,
            )
        by_person = where(
            is_calculated(person_total, calculated_total)
            & (person_each_income != KEEP_CENTS),
            rounded_total,
            round_snap_amount(
                counted_part(person_total, share, person_each_income),
                person_each_income,
                is_counted_whole,
            ),
        )
        rounded_by_unit = sum(
            round_snap_amount(add(spm_unit, period, [source]), each_income)
            for source in p.unearned_spm_unit
        )
        by_unit = where(each_income == KEEP_CENTS, by_unit, rounded_by_unit)
    return round_snap_amount(spm_unit.sum(by_person) + by_unit, rounding.amount)


class snap_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP unearned income"
    documentation = "Unearned income for calculating the SNAP benefit"
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(2)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        share = spm_unit.members("snap_income_counted_share", period)
        rounding = snap_rounding(spm_unit, period, parameters)
        return counted_unearned_income(spm_unit, period, parameters, share, rounding)
