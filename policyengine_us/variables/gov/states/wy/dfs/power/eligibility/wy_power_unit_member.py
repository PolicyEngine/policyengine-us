from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def _receives_ssi(person, period):
    return person("ssi", period) > 0


def _dependent_child(person, period, parameters):
    # W.S. 42-2-104(b), as in wy_power_parent_of_ssi_child.
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    student = person("is_in_secondary_school", period.this_year)
    return person("age_in_month", period) < where(student, p.student, p.non_student)


class wy_power_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Wyoming POWER assistance unit"
    definition_period = MONTH
    defined_for = StateCode.WY
    reference = (
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-500-extended-menu/",
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=14",
    )

    documentation = (
        "Under W.S. 42-2-104(b), enter monthly_age across a birthday. "
        "For an 18-year-old pupil, enter is_in_secondary_school as true "
        "even on a separate return. Zero wages and full-time college attendance "
        "do not establish secondary attendance. Blank and false both use the "
        "nonstudent limit. Before 18, a pupil's wages count only if "
        "is_full_time_student is false. "
        "If overriding wy_power_unit_member, enter a value "
        "for every person in the unit for that month. "
        "DFS Section 507 excludes SSI recipients and grown children who are no "
        "longer dependent and live with another adult caretaker. Use "
        "parent_1_id or parent_2_id to identify a grown child at least 13 "
        "years older than the youngest dependent child. A positive "
        "own_children_in_household keeps a young second parent in the unit. "
        "Enter this count for each person because supplying it for one "
        "sets missing entries to zero (false)."
    )

    def formula(person, period, parameters):
        excluded = _grown_child_with_other_adult(person, period, parameters)
        return ~_receives_ssi(person, period) & ~excluded


def _grown_child_with_other_adult(person, period, parameters):
    year = period.this_year
    age = person("age_in_month", period)
    adult = age >= 18
    child = _dependent_child(person, period, parameters)
    # The 13 years are an estimate, so compare the ages for the year.
    yearly_age = person("age", year)
    youngest = person.spm_unit.min(where(child, yearly_age, np.inf))
    first, second = co_resident_parent_indices(person, year)
    unit = person.spm_unit.reference_entity.members_entity_id
    with_parent = ((first >= 0) & (unit[first] == unit)) | (
        (second >= 0) & (unit[second] == unit)
    )
    # Sections 506 and 507 keep both parents, even on separate returns.
    filer = person("is_tax_unit_head_or_spouse", year)
    grown_child = (
        adult
        & ~child
        & ~person("is_parent", year)
        & (person("ssi_co_resident_spouse_index", year) < 0)
        & ~(filer & person.tax_unit.any(child))
        & person.spm_unit.any(child)
        & (with_parent | (yearly_age - youngest < 13))
    )
    # Keep a sole adult sibling. A caretaker on SSI still counts here.
    other_adult = person.spm_unit.any(adult & ~grown_child)
    return grown_child & other_adult
