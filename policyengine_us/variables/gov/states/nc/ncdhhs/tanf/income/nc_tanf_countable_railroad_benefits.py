from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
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
        # WF-114 page 1 counts unearned income "actually received". It adds a
        # withheld Medicare premium back for Social Security and doesn't say
        # for railroad annuities, so the premium stays out.
        withheld = person("railroad_benefits_medicare_premium_withheld", period)
        countable = max_(recurring - max_(withheld, 0), 0)
        # WF-114 section I counts the income of children and their parents,
        # "biological, adoptive, step", and not a non-parent caretaker's.
        age_limit = parameters(period).gov.states.nc.ncdhhs.tanf.eligibility.age_limit
        child = person("age", period) < age_limit
        parent = is_parent_of_child_in_spm_unit(person, period, child)
        parent_or_spouse = person.marital_unit.any(parent)
        # A parent needs parent ids, is_parent or own_children_in_household. With
        # none of them, the inputs can't tell a parent from a caretaker, and the
        # adult's benefits stay out. A unit without a child is ineligible.
        counted = child | parent_or_spouse | ~person.spm_unit.any(child)
        return where(counted, countable, 0)
