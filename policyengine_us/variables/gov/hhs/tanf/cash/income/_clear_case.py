from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)

# A person this much older than a child could be the child's parent.
PARENT_AGE_GAP = 12


def _receives_ssi(person, year):
    """Whether a person gets SSI in any month, entered or calculated."""
    receives = add(person, year, ["receives_ssi"]) > 0
    takes_up = person("takes_up_ssi_if_eligible", year)
    for month in year.get_subperiods(MONTH):
        # An entered payment leaves zero for everybody else (Core #810).
        calculated = takes_up & (person("ssi_if_takes_up", month) > 0)
        own = reported(person, "ssi", month)
        receives = receives | where(own, person("ssi", month) > 0, calculated)
    return receives


def income_is_in_case(person, year):
    """Whether a person's income surely belongs to the one cash aid case in the home.

    It is false for somebody on SSI. It is also false for everybody in a home
    without a child, with two tax returns, with a person besides the head and
    spouse who is old enough to be a child's parent, or with a grandparent who
    raises a grandchild. Somebody there may be outside the case.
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
    return (
        home.any(child)
        & one_return
        & ~home.any(possible_parent)
        & ~home.any(raises_grandchild)
        & ~_receives_ssi(person, year)
    )
