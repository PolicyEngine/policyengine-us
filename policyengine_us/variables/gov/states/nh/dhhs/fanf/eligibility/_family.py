"""Who is a dependent child and who is a parent in a New Hampshire FANF family."""

from policyengine_us.model_api import where
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    is_parent_of_any,
)


def is_dependent_child(person, period, parameters):
    # RSA 167:78 VI. For a student the model uses the federal limit of 19.
    # If the whole family is that young, its oldest person is no child here.
    year = period.this_year
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    age = person("age", year)
    age_limit = where(person("is_in_secondary_school", year), p.student, p.non_student)
    child = (age < age_limit) & ~person("is_tax_unit_head_or_spouse", year)
    is_oldest = person.get_rank(person.spm_unit, -age) == 0
    return child & (person.spm_unit.any(~child) | ~is_oldest)


def is_parent_of_dependent_child(person, period, parameters):
    # Anybody whom an entry names as a parent of a dependent child of the
    # family. In a family without such an entry, everybody who is no child.
    year = period.this_year
    child = is_dependent_child(person, period, parameters)
    has_entry = person.spm_unit.any(
        person("is_parent", year) | has_parent_ids(person, year)
    )
    return where(has_entry, is_parent_of_any(person, year, child), ~child)
