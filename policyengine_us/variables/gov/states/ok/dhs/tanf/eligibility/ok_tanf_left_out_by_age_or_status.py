from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


def _dependent_at_home(person, year):
    """Dependents whose tax unit's head belongs to the same SPM unit."""
    spm_unit = person.spm_unit.reference_entity.members_entity_id
    head = person("is_tax_unit_head", year)
    head_spm_unit = person.tax_unit.max(where(head, spm_unit, -1))
    return person("is_tax_unit_dependent", year) & (head_spm_unit == spm_unit)


def _left_out(person, period, parameters):
    year = period.this_year
    # OAC 340:10-3-56(a)(3)(F): the alienage requirement.
    without_status = ~person("is_citizen_or_legal_immigrant", year)
    # OAC 340:10-3-56(a)(1) and (2) let in children, their parents, a
    # stepparent or caretaker in some cases, and a pregnant applicant.
    child = person("ok_tanf_is_dependent_child", period)
    parent = (
        person("is_parent", year)
        | (person("own_children_in_household", year) > 0)
        | (linked_child_count(person, year) > 0)
    )
    # At 18 the entries often don't say whether somebody still goes to school.
    # Without a birth month or a failed school requirement, such a person
    # stays in the case.
    age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit.student
    birth_month = person("ok_tanf_birth_month", year)
    past_child_age = ~child & (
        (person("age", year) >= age_limit)
        | ((birth_month >= 1) & (birth_month <= 12))
        | person("is_in_secondary_school", year)
    )
    adult_dependent = (
        _dependent_at_home(person, year)
        & past_child_age
        & ~parent
        & ~person("is_pregnant", year)
    )
    # Other rules already leave these people out.
    already_out = person("ok_tanf_adult_outside_case", period) | person(
        "ok_tanf_receives_ssi", period
    )
    return (without_status | adult_dependent) & ~already_out


class ok_tanf_left_out_by_age_or_status(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Left out of the Oklahoma TANF case for age or immigration status"
    documentation = (
        "True for a person without qualifying immigration status, and for a "
        "tax dependent of somebody in the same SPM unit who is past the age "
        "limit for children and neither a parent nor pregnant, such as a "
        "brother or sister of 19. False for "
        "people who are out of the case because of SSI, SSP or "
        "ok_tanf_adult_outside_case. If a dependent of 19 or older has a "
        "child in the home, enter is_parent or own_children_in_household for "
        "them. The rule applies from July 2023, like the rest of the "
        "children-only standards."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-56",
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-15-1",
    )
    defined_for = StateCode.OK

    def formula_2023_07_01(person, period, parameters):
        return _left_out(person, period, parameters)

    def formula_2026_01_01(person, period, parameters):
        return _left_out(person, period, parameters) & (person("ok_ssp", period) <= 0)
