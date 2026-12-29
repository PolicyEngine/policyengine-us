from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class nh_ccap_lives_with_specified_relative(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.NH
    label = "Lives with a specified relative for New Hampshire Child Care Scholarship"
    reference = (
        "https://gc.nh.gov/rsa/html/XII/167/167-78.htm",
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
    )
    documentation = (
        "RSA 167:78 VI and XXIII. Supply residence directly for other specified "
        "relatives or unrelated adults. Without parent IDs, an older adult in "
        "the same tax unit stands in for a relative only for an explicitly "
        "identified dependent who is not a parent. "
        "For a teenage parent living with their own parent, supply that "
        "parent’s ID or enter residence directly."
    )

    def formula(person, period, parameters):
        first, second = co_resident_parent_indices(person, period)
        age = person("age", period)
        role = person("tax_unit_role_input", period)
        dependent = role == role.possible_values.DEPENDENT
        oldest_adult = person.tax_unit.max(where(person("is_adult", period), age, 0))
        return where(
            has_parent_ids(person, period),
            (first >= 0) | (second >= 0),
            dependent & (oldest_adult > age) & ~person("is_parent", period),
        )
