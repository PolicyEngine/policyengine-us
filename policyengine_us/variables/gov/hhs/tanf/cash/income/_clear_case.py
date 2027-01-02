from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import (
    FIRST_PUPIL_AGE,
    LAST_PUPIL_AGE,
    has_entry,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)

# A person this much older than a child could be the child's parent.
PARENT_AGE_GAP = 12


def unless_total_entered(person, total, period, amount):
    """Leave the amount out for a person whose total for the month was entered.

    Core also fills missing rows with zero. Check the person's own entry
    without calculating other months, which may lack a source list.
    """
    if not has_input_for_period(person.simulation, total, period):
        return amount
    entered = reported(person, total, period) | (person(total, period) > 0)
    return where(entered, 0, amount)


def school_status_for_earnings(person, period):
    """Use completed years for the Hawaii and New Hampshire pupil defaults."""
    year = period.this_year
    age = person("age", year)
    school_age = (age >= FIRST_PUPIL_AGE) & (age < LAST_PUPIL_AGE + 1)
    in_school = person("is_in_k12_school", year) | (
        school_age & ~has_entry(person, "is_in_k12_school", period)
    )
    full_time = person("is_full_time_student", year) | (
        (in_school | person("is_full_time_college_student", year))
        & ~has_entry(person, "is_full_time_student", period)
    )
    return in_school, full_time


def income_is_in_case(person, year):
    """Whether a person's income surely belongs to the one cash aid case in the home.

    It is false for somebody on SSI. It is also false for everybody in a home
    without a child, with two tax returns, with a person besides the head and
    spouse who is old enough to be a child's parent, or with a grandparent who
    raises a grandchild. Somebody there may be outside the case. Only in Hawaii,
    Kansas, New Mexico and New Hampshire do we leave out children whose two
    parent IDs name people outside the home when identifying a parent.
    """
    # `person.spm_unit` gives each person the value of the home.
    home = person.spm_unit
    age = person("age", year)
    child = age < 18
    youngest = home.min(where(child, age, np.inf))
    one_return = home.sum(person("is_tax_unit_head", year)) == 1
    possible_parent = ~person("is_tax_unit_head_or_spouse", year) & (
        age >= youngest + PARENT_AGE_GAP
    )
    raises_grandchild = person("is_grandparent_raising_grandchild", year)
    first, second = co_resident_parent_indices(person, year)
    two_named = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    state = person.household("state_code", year)
    # Only these four states use absent parents to rule out the head as a parent.
    check_parents = (
        (state == StateCode.HI)
        | (state == StateCode.KS)
        | (state == StateCode.NM)
        | (state == StateCode.NH)
    )
    parents_elsewhere = check_parents & two_named & (first < 0) & (second < 0)
    receives_ssi = (person("ssi", year) > 0) | (add(person, year, ["receives_ssi"]) > 0)
    return (
        home.any(child & ~parents_elsewhere)
        & one_return
        & ~home.any(possible_parent)
        & ~home.any(raises_grandchild)
        & ~receives_ssi
    )
