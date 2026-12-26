from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.eligibility._tanf_cash_this_month import (
    tanf_income_this_month,
)
from policyengine_us.variables.gov.usda.snap.income.snap_rounding_helpers import (
    KEEP_CENTS,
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
    if "tanf" in p.unearned_spm_unit:
        # The sum above has a twelfth of the year's TANF.
        tanf = tanf_income_this_month(spm_unit, period, parameters)
        by_unit = by_unit + (tanf - add(spm_unit, period, ["tanf"]))
    each_income = rounding.each_income
    if np.any(each_income != KEEP_CENTS):
        person_each_income = spm_unit.project(each_income)
        # Add what rounding each source changes, unless the person's total was
        # entered directly. An entered total rounds once, as one amount.
        calculated_total = calculated_unearned_income(person, period, parameters)
        change = 0
        for source in p.unearned:
            amount = add(person, period, [source]) * share
            if source == "interest_income":
                # Interest that the state excludes isn't in the person's total.
                amount = amount * ~excludes_account_interest(person, period, parameters)
            rounded = round_snap_amount(amount, person_each_income)
            change = change + (rounded - amount)
        by_person = where(
            is_calculated(person_total, calculated_total), by_person + change, by_person
        )
        for source in p.unearned_spm_unit:
            amount = tanf if source == "tanf" else add(spm_unit, period, [source])
            by_unit = by_unit + (round_snap_amount(amount, each_income) - amount)
        by_person = round_snap_amount(by_person, person_each_income)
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
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(2)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        share = spm_unit.members("snap_income_counted_share", period)
        rounding = snap_rounding(spm_unit, period, parameters)
        return counted_unearned_income(spm_unit, period, parameters, share, rounding)
