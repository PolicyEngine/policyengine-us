from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.oh.odjfs.owf.oh_owf_withheld_with_take_up import (
    calculated_owf_units,
    payment_entered,
)
from policyengine_us.variables.gov.usda.snap.eligibility._tanf_cash_this_month import (
    tanf_income_this_month,
)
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
    unearned_source,
)


# The state cash aid that SNAP counts by the month: the state's yearly total in `tanf`,
# and the variable with each month's payable grant before take-up.
MONTHLY_GRANTS = {
    "ca_tanf": "ca_tanf_payable_grant",
}


def unit_income(spm_unit, period, parameters, source):
    """The month's income from an SPM unit-level `source`."""
    if source != "tanf":
        return add(spm_unit, period, [source])
    # `tanf` is a yearly total, so `amount` is a twelfth of the year's grants, except in
    # Arkansas, where it is the month's own grant (see tanf_income_this_month). 7 CFR
    # 273.10(c)(2)(i) counts income "only in the month it is expected to be received".
    amount = tanf_income_this_month(spm_unit, period, parameters)
    # The grants in MONTHLY_GRANTS can change during the year, so count the month's own
    # grant. Other states keep the twelfth, and so does a year's total that was entered
    # or that a reform changed. A CalWORKs unit that counts an adult whom the manual
    # leaves out keeps the twelfth too (see ca_tanf_has_other_adult).
    year = period.this_year
    simulation = spm_unit.simulation
    # OAC 5101:1-23-40(E) can leave a month unpaid. Under 7 CFR
    # 273.10(c)(2)(i), count calculated cash after withholding and proration.
    ohio = calculated_owf_units(spm_unit, year, parameters)
    if ohio.any():
        for month in year.get_subperiods(MONTH):
            ohio = ohio & ~payment_entered(spm_unit, "oh_owf", month)
        # Use one basis throughout the year, including when a reform
        # changes the total or the available entries are incomplete.
        grants = add(spm_unit, year, ["oh_owf"])
        by_month = ohio & is_calculated(spm_unit("tanf", year), grants)
        amount = where(by_month, spm_unit("oh_owf", period), amount)
    if any(
        has_input_for_period(simulation, total, year)
        for total in ("tanf", "tanf_if_takes_up")
    ):
        return amount
    takes_up = spm_unit("takes_up_tanf_if_eligible", year)
    for state_total, monthly_grant in MONTHLY_GRANTS.items():
        if has_input_for_period(simulation, state_total, year):
            continue
        state_grants = add(spm_unit, year, [monthly_grant]) * takes_up
        is_state_total = is_calculated(spm_unit("tanf", year), state_grants)
        by_month = is_state_total & ~spm_unit("ca_tanf_has_other_adult", year)
        amount = where(by_month, spm_unit(monthly_grant, period) * takes_up, amount)
    return amount


def counted_unearned_income(spm_unit, period, parameters, share, rounding):
    """Monthly unearned income at each member's counted `share`."""
    person = spm_unit.members
    p = parameters(period).gov.usda.snap.income.sources
    person_total = person("snap_unearned_income_person", period)
    by_person = person_total * share
    unit_amounts = [
        unit_income(spm_unit, period, parameters, source)
        for source in p.unearned_spm_unit
    ]
    by_unit = sum(unit_amounts)
    each_income = rounding.each_income
    if np.any(each_income != KEEP_CENTS):
        person_each_income = spm_unit.project(each_income)
        # Add up the rounded sources, unless the person's total was entered
        # directly. An entered total rounds once, as one amount.
        calculated_total = calculated_unearned_income(person, period, parameters)
        is_counted_whole = share == 1
        rounded_total = 0
        for source in p.unearned:
            amount = unearned_source(person, period, source)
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
            round_snap_amount(amount, each_income) for amount in unit_amounts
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
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(2)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        share = spm_unit.members("snap_income_counted_share", period)
        rounding = snap_rounding(spm_unit, period, parameters)
        return counted_unearned_income(spm_unit, period, parameters, share, rounding)
