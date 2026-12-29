from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class ut_fep_child_support_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Child support deducted for Utah FEP"
    documentation = (
        "Calculated result, not an input. Deduct the year's child support "
        "only when all adults appear to belong to the case. From March 2009 an "
        "amount in ut_fep_child_support_paid, zero included, counts for its "
        "month. The other months share the rest of the year's support."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.utah.gov/wp-content/uploads/uac09_03.pdf#page=270",
        "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=211",
    )
    defined_for = StateCode.UT

    def formula(spm_unit, period, parameters):
        in_case = spm_unit("ut_fep_all_adults_in_case", period.this_year)
        return where(in_case, add(spm_unit, period, ["child_support_expense"]), 0)

    def formula_2009_03_01(spm_unit, period, parameters):
        person = spm_unit.members
        in_case = person.spm_unit("ut_fep_all_adults_in_case", period.this_year)
        entered, share = months_without_entry(person, period)
        paid_this_month = person("ut_fep_child_support_paid", period)
        return spm_unit.sum(where(entered, paid_this_month, where(in_case, share, 0)))


def months_without_entry(person, period):
    """Whether this month has its own amount, and else its share of the rest.

    The payer's monthly amounts come out of the year's support first, so the
    year never counts more than the larger of the two.
    """
    name = "ut_fep_child_support_paid"
    year = period.this_year
    entered_now = reported(person, name, period)
    blank_months = np.zeros(person.count)
    known = np.zeros(person.count)
    for month in year.get_subperiods(MONTH):
        entered = reported(person, name, month)
        blank_months += ~entered
        known += where(entered, person(name, month), 0)
    rest = max_(person("child_support_expense", year) - known, 0)
    share = where(
        blank_months == MONTHS_IN_YEAR,
        person("child_support_expense", period),
        rest / max_(blank_months, 1),
    )
    return entered_now, share
