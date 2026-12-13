from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
    possible_parent,
)


class nc_tanf_countable_railroad_benefits(Variable):
    value_type = float
    entity = Person
    label = "North Carolina Work First countable railroad retirement benefits"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NC
    reference = (
        # PDF pages 1-2, 15, 18, 48
        "https://policies.ncdhhs.gov/wp-content/uploads/wf-114_1-2-2024.pdf#page=1",
    )

    def formula(person, period, parameters):
        # WF-114 section XVI: an ongoing case's lump sum is a resource, not
        # income. A new case's counts only in its application month, which an
        # annual amount can't show, so it is left out too
        # (PolicyEngine/policyengine-us#11287).
        recurring = person("railroad_benefits_excluding_retroactive_lump_sum", period)
        withheld = person("railroad_benefits_medicare_premium_withheld", period)
        countable = max_(recurring - max_(withheld, 0), 0)
        # WF-114 section I counts the income of children and their parents,
        # "biological, adoptive, step", and not a non-parent caretaker's.
        age_limit = parameters(period).gov.states.nc.ncdhhs.tanf.eligibility.age_limit
        child = person("age", period) < age_limit
        parent = is_parent_of_child_in_spm_unit(person, period, child)
        parent_or_spouse = person.marital_unit.any(parent)
        # Count every adult's benefits when there is no child, or when a child
        # has neither parent ids nor another unit member who may be their
        # parent. An is_parent input of False can't settle that: one input
        # anywhere gives everyone without one the same False. Parent ids can,
        # including an id that names a parent who lives elsewhere.
        unit = person.spm_unit
        possible = possible_parent(person, period)
        other_possible_parents = unit.sum(possible) - possible
        parent_unknown = (
            child & ~has_parent_ids(person, period) & (other_possible_parents == 0)
        )
        counted = child | parent_or_spouse | unit.any(parent_unknown) | ~unit.any(child)
        return where(counted, countable, 0)
