from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.gov.hhs.tanf.cash.income._military_pension import (
    counted_military_pension,
)
from policyengine_us.variables.gov.states.nh.dhhs.fanf.income.nh_fanf_countable_income import (
    fanf_amount,
)


def is_clear_member(person, year):
    """Include minors, the head and spouse. Others keep the earlier result.

    If the spouse could be a grown child, the whole home keeps that result.
    """
    age = person("age", year)
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    home = person.spm_unit
    head_age = home.max(where(head, age, 0))
    maybe_grown_child = spouse & (age <= head_age - PARENT_AGE_GAP)
    member = (age < 18) | head | spouse
    return member & ~home.any(maybe_grown_child)


class nh_fanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "New Hampshire FANF gross unearned income"
    definition_period = MONTH
    unit = USD
    reference = ("https://gc.nh.gov/rules/state_agencies/he-w600.html",)
    defined_for = StateCode.NH

    # Preserve precision when combining SSI and other income.
    dtype = np.float64

    def formula(person, period, parameters):
        # Current He-W 654.04(c)-(d). Earlier years were not checked.
        counts = person("nh_fanf_ssi_counts", period)
        ssi = where(counts, fanf_amount(person("ssi", period)), 0)
        yearly = counted_military_pension(person, period.this_year)
        if np.any(yearly > 0):
            yearly = where(is_clear_member(person, period.this_year), yearly, 0)
        pension = fanf_amount(yearly / MONTHS_IN_YEAR)
        return fanf_amount(person("tanf_gross_unearned_income", period)) + ssi + pension
