from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


def is_grown_sibling_without_income(person, period, parameters, filer):
    """Whether every child in the unit is this adult's brother or sister.

    The children and the adult must all name the same parent, who heads a
    return or is the spouse there and lives in the same unit. An adult with
    income stays, because the model counts everybody's income in the unit. So
    does an adult whom somebody else can claim as a dependent: A-1424 takes
    their needs off the parents' income, and the model doesn't do that yet.
    """
    year = period.this_year
    p = parameters(period).gov.states.tx.tanf.age_threshold
    # At 18 a full-time student is still a child here. Without an answer of the
    # person's own nobody can tell, and they stay.
    school = "is_full_time_student"
    student = person(school, year) | ~reported(person, school, year)
    age_limit = where(student, p.student_dependent, p.minor_child)
    grown = person("age_in_month", period) >= age_limit
    child = person("tx_tanf_age_eligible_child", period)
    children = person.spm_unit.sum(child)
    named_by = linked_child_count(person, year, child)
    unit = person.spm_unit.reference_entity.members_entity_id
    sibling = np.zeros(person.count, dtype=bool)
    for parent in co_resident_parent_indices(person, year):
        sibling |= (
            (parent >= 0)
            & filer[parent]
            & (unit[parent] == unit)
            & (named_by[parent] == children)
        )
    childless = (linked_child_count(person, year) == 0) & (
        person("own_children_in_household", year) == 0
    )
    income = person("tx_tanf_gross_earned_income", period) + person(
        "tx_tanf_gross_unearned_income", period
    )
    supported = person("claimable_as_dependent_on_another_return", year) | person(
        "claimed_as_dependent_on_another_return", year
    )
    return grown & (children > 0) & sibling & childless & (income == 0) & ~supported


class tx_tanf_eligible_parent(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible parent for Texas TANF (included in certified group)"
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-104",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-102",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-220-tanf",
    )
    defined_for = StateCode.TX

    def formula(person, period, parameters):
        # Per § 372.104, parents living in household must be included in certified group
        is_parent = person("is_tax_unit_head_or_spouse", period) | person(
            "tx_tanf_claimed_second_parent", period
        )

        # Must meet inclusion requirements
        inclusion_requirements = person("tx_tanf_categorically_eligible_person", period)

        # A-221 leaves out a grown child or a grandparent with a return of their own.
        outside = person("tx_tanf_outside_adult", period)

        return is_parent & inclusion_requirements & ~outside

    def formula_2010_01_01(person, period, parameters):
        is_parent = person("is_tax_unit_head_or_spouse", period) | person(
            "tx_tanf_claimed_second_parent", period
        )
        inclusion_requirements = person("tx_tanf_categorically_eligible_person", period)
        # A-221 leaves out a grown child or a grandparent with a return of their own.
        outside = person("tx_tanf_outside_adult", period)
        # The state's age limits, which a grown sibling needs, start in 2010.
        grown_sibling = is_grown_sibling_without_income(
            person, period, parameters, is_parent
        )
        return is_parent & inclusion_requirements & ~outside & ~grown_sibling
