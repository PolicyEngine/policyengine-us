from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.id.tafi.eligibility.id_tafi_age import (
    age_in_tafi_month,
)
from policyengine_us.variables.gov.states.id.tafi.eligibility.id_tafi_caretaker_status import (
    has_tafi_caretaker,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    is_parent_of_child_in_spm_unit,
    linked_child_count,
)


def _dependent_child(spm_unit, period, age_limit):
    age = age_in_tafi_month(spm_unit.members, period)
    caretaker = has_tafi_caretaker(spm_unit.members, period, age, age_limit)
    return (age >= 0) & (age < age_limit) & caretaker


def _pregnant_and_medically_unable_to_work(spm_unit, period):
    pregnant = spm_unit.members("is_pregnant", period.this_year)
    medically_unable = spm_unit.members("id_tafi_medically_unable_to_work", period)
    return pregnant & medically_unable


def _family_members(person, period, children, pregnancy, age_limit):
    # Section 101. Keep the full applying unit if any qualifying child
    # could depend on a caretaker relative instead of a resident parent.
    first, second = co_resident_parent_indices(person, period.this_year)
    units = person.spm_unit.reference_entity.members_entity_id
    linked = ((first >= 0) & (units[first] == units)) | (
        (second >= 0) & (units[second] == units)
    )
    resolved = person.spm_unit.any(children) & ~person.spm_unit.any(children & ~linked)
    parent = is_parent_of_child_in_spm_unit(person, period.this_year, children)
    # A child who names one parent may live with the other one, too.
    year = period.this_year
    one_id = (person("parent_1_id", year) != 0) ^ (person("parent_2_id", year) != 0)
    parent |= person.spm_unit.any(children & one_id) & (
        person("own_children_in_household", year) > linked_child_count(person, year)
    )
    spouse = (
        (person.marital_unit.nb_persons() == 2)
        & (person.marital_unit.min(units) == person.marital_unit.max(units))
        & person.marital_unit.any(parent)
    )
    minor = age_in_tafi_month(person, period) < age_limit
    return ~resolved | minor | parent | spouse | pregnancy


def archived_qualifiers(spm_unit, period, p):
    child = _dependent_child(spm_unit, period, p.dependent_child_age_limit)
    person = spm_unit.members
    married = (person.marital_unit.nb_persons() == 2) | person(
        "id_tafi_child_has_married", period
    )
    receives_ssi = spm_unit.members("ssi", period) > 0
    qualifying_child = child & ~married & ~receives_ssi

    months_until_due = spm_unit.members("id_tafi_months_until_due", period)
    has_other_children = person("id_tafi_has_other_children", period)
    qualifying_pregnancy = (
        _pregnant_and_medically_unable_to_work(spm_unit, period)
        & (months_until_due >= 0)
        & (months_until_due <= p.pregnancy_months_before_due)
        & ~has_other_children
    )
    return qualifying_child, qualifying_pregnancy


def current_qualifiers(spm_unit, period, p):
    child = _dependent_child(spm_unit, period, p.dependent_child_age_limit)
    pregnancy_month = spm_unit.members("current_pregnancy_month", period)
    qualifying_pregnancy = _pregnant_and_medically_unable_to_work(spm_unit, period) & (
        pregnancy_month >= p.third_trimester_start_month
    )
    return child, qualifying_pregnancy


def _applying_family(person, period, p, qualifiers):
    child, pregnancy = qualifiers
    child_only = person("id_tafi_child_only_recipient", period)
    included = child_only | ~person.spm_unit.any(child_only)
    foster = person("id_tafi_receives_foster_care_payment", period)
    return _family_members(
        person,
        period,
        included & ~foster & child,
        pregnancy,
        p.dependent_child_age_limit,
    )


class id_tafi_family_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Idaho TAFI family"
    definition_period = MONTH
    defined_for = StateCode.ID
    # Before the parent-link rules, the entire unit counts.
    default_value = True
    reference = (
        "https://adminrules.idaho.gov/rules/2021%20Archive/16/160308.pdf#page=10",
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=10",
        "https://adminrules.idaho.gov/rules/current/16/160308.pdf#page=3",
    )

    def formula_2021_07_01(person, period, parameters):
        p = parameters(period).gov.states.id.tafi.eligibility
        qualifiers = archived_qualifiers(person.spm_unit.reference_entity, period, p)
        return _applying_family(person, period, p, qualifiers)

    def formula_2026_07_01(person, period, parameters):
        p = parameters(period).gov.states.id.tafi.eligibility
        qualifiers = current_qualifiers(person.spm_unit.reference_entity, period, p)
        return _applying_family(person, period, p, qualifiers)
