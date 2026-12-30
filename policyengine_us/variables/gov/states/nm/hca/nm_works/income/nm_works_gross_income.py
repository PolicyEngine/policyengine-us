from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.gov.hhs.tanf.cash.income._military_pension import (
    counted_military_pension,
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


class nm_works_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Mexico Works gross income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0520.html"
    defined_for = StateCode.NM

    def formula(spm_unit, period):
        person = spm_unit.members
        member = person("nm_works_benefit_group_member", period)
        income = add(
            person,
            period,
            ["nm_works_earned_income_person", "tanf_gross_unearned_income"],
        )
        pension = counted_military_pension(person, period.this_year) / MONTHS_IN_YEAR
        if np.any(pension > 0):
            pension = where(is_clear_member(person, period.this_year), pension, 0)
        return spm_unit.sum(where(member, income + pension, 0))
