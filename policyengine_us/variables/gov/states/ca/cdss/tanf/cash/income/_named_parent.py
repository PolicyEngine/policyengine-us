from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


def parent_of_every_child_at_home(person, year):
    """Whether the parent ids of every child in the home name this person.

    MPP 82-820.3 puts this parent into the assistance unit, with a tax
    return of their own or not. All the children must share one SPM unit.
    """
    child = person("age", year) < 18
    children = person.household.sum(child)
    together = person.spm_unit.sum(child) == children
    named = linked_child_count(person, year, child) == children
    return named & together & (children > 0)
