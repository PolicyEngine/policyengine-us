from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP as SMALLEST_AGE_GAP,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
    possible_parent,
)


class me_tanf_minor_maintains_home(Variable):
    value_type = bool
    entity = Person
    label = "Minor parent or pregnant minor who maintains a home for Maine TANF"
    documentation = (
        "Whether a person under 18 who lives without any adult is a parent of "
        "another SPM unit member, or is pregnant and alone in the SPM unit. "
        "own_children_in_household, is_parent and the parent ids say who is a "
        "parent. When the only parent ID of a child at least 12 years younger "
        "names someone living elsewhere, a minor who reports a child counts as "
        "the other parent. "
        "A sibling who reports no child needs no entry to be left out. "
        "When the child has no parent IDs, anyone at least 15 years older "
        "counts as a parent unless they deny parenthood and neither a "
        "child count nor a link identifies them as a parent."
    )
    definition_period = YEAR
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=31",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=32",
    )
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        return infer_minor_maintains_home(person, period, parameters)


def infer_minor_maintains_home(person, period, parameters):
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    age = person("age", period)
    # Section E(3)(b)(ii): a minor who lives with an adult relative doesn't
    # maintain the home. The entries don't say who is a relative.
    lives_without_adult = ~person.household.any(age >= p.non_student)

    everyone = np.ones(person.count, dtype=bool)
    entered_parent = is_parent_of_child_in_spm_unit(person, period, everyone)
    unit = person.spm_unit
    # A blank or repeated ID leaves room for a second parent. Siblings
    # can share these entries, so require a separate report of a child.
    id_1 = person("parent_1_id", period)
    id_2 = person("parent_2_id", period)
    first, second = co_resident_parent_indices(person, period)
    has_ids = has_parent_ids(person, period)
    one_absent_parent = (
        has_ids
        & ((id_1 == 0) | (id_2 == 0) | (id_1 == id_2))
        & (first < 0)
        & (second < 0)
    )
    youngest = unit.min(where(one_absent_parent, age, np.inf))
    entered_parent = entered_parent | (
        possible_parent(person, period) & (age - youngest >= SMALLEST_AGE_GAP)
    )
    # The age gap isn't Maine's rule. It stands in for a missing entry.
    unnamed_child_age = where(has_ids, np.inf, age)
    parent_by_age = age - unit.min(unnamed_child_age) >= PARENT_AGE_GAP
    nonparent = reported(person, "is_parent", period) & ~person("is_parent", period)
    parent_by_age &= ~nonparent | (person("own_children_in_household", period) > 0)

    # Section E(2)(b): a pregnant person without a child gets an adult-only
    # grant.
    pregnant_alone = person("is_pregnant", period) & (unit.nb_persons() == 1)
    return lives_without_adult & (entered_parent | parent_by_age | pregnant_alone)
