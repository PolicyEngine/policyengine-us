from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.wa.dcyf.wccc.eligibility.wa_wccc_is_outside_family import (
    outside_family,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


def countable_sources(person, period, parameters, outside):
    # WAC 110-15-0070(1)(k) excludes a minor child's earnings. A teen
    # parent or a filer heading the family can have countable earnings.
    year = period.this_year
    # A neighbor's direct filing flags can fill missing answers with False.
    # Keep explicit answers and recover each missing flag from the return.
    age = person("age", year)
    role = person("tax_unit_role_input", year)
    supplied = person.tax_unit("tax_unit_roles_supplied", year)
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    minor_head = (person.tax_unit.max(age) < 18) & (
        person.get_rank(person.tax_unit, -age) == 0
    )
    head = head | (
        ~reported(person, "is_tax_unit_head", year)
        & where(supplied, role == role.possible_values.HEAD, minor_head)
    )
    spouse = spouse | (
        ~reported(person, "is_tax_unit_spouse", year)
        & where(
            supplied,
            role == role.possible_values.SPOUSE,
            person.marital_unit.nb_persons() == 2,
        )
    )
    minor_child = (
        (age < 18)
        & ~(
            person("is_parent", year)
            | (person("own_children_in_household", year) > 0)
            | (linked_child_count(person, year) > 0)
        )
        & ~(head | spouse)
    )
    earnings = (
        "employment_income",
        "self_employment_income",
        "farm_operations_income",
        "wa_wccc_practice_profit",
    )
    for source in parameters(period).gov.states.wa.dcyf.wccc.sources:
        yield source, (outside | minor_child if source in earnings else outside)


class wa_wccc_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington WCCC countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0060",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0065",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0070",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        outside = outside_family(person, period) | person(
            "wa_wccc_custodian_not_counted", period
        )
        # Preserve the order of aggregation for households with multiple earners.
        income = 0
        for source, excluded in countable_sources(person, period, parameters, outside):
            income = income + spm_unit.sum(where(excluded, 0, person(source, period)))
        paid = person("child_support_expense", period)
        return income - spm_unit.sum(where(outside, 0, paid))
