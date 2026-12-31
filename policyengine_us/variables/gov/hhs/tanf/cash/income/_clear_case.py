from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    parents_live_elsewhere,
)

# A person this much older than a child could be the child's parent.
PARENT_AGE_GAP = 12


def income_is_in_case(person, period):
    """Whether a person's income surely belongs to the one cash aid case in the home.

    It is false for somebody on SSI that month. It is also false for the adults if
    both parent ids of each child name people who live elsewhere, because then a
    relative raises the children. It is also false for everybody in a home
    without a child, with two tax returns, with a person besides the head and
    spouse who is old enough to be a child's parent, or with a grandparent who
    raises a grandchild. Somebody there may be outside the case.
    """
    year = period.this_year
    # `person.spm_unit` gives each person the value of the home.
    home = person.spm_unit
    age = person("age", year)
    child = age < 18
    own_child = child & ~parents_live_elsewhere(person, year)
    youngest = home.min(where(child, age, np.inf))
    one_return = home.sum(person("is_tax_unit_head", year)) == 1
    possible_parent = ~person("is_tax_unit_head_or_spouse", year) & (
        age >= youngest + PARENT_AGE_GAP
    )
    raises_grandchild = person("is_grandparent_raising_grandchild", year)
    receives_ssi = (person("ssi", year) > 0) | person("receives_ssi", period)
    return (
        (child | home.any(own_child))
        & one_return
        & ~home.any(possible_parent)
        & ~home.any(raises_grandchild)
        & ~receives_ssi
    )
