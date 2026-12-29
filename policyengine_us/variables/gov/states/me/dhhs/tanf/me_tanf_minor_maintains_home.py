from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
)


class me_tanf_minor_maintains_home(Variable):
    value_type = bool
    entity = Person
    label = "Minor parent or pregnant minor who maintains a home for Maine TANF"
    documentation = (
        "Whether a person under 18 who lives without any adult is a parent of "
        "another SPM unit member, or is pregnant and alone in the SPM unit. "
        "own_children_in_household, is_parent and the parent ids say who is a "
        "parent. For a child without a parent id, so does an age at least 15 "
        "years above the child's. A brother or sister that much older counts as "
        "the parent unless the child's parent ids are entered."
    )
    definition_period = YEAR
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=31",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=32",
    )
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        age = person("age", period)
        # Section E(3)(b)(ii): a minor who lives with an adult relative doesn't
        # maintain the home. The entries don't say who is a relative.
        lives_without_adult = ~person.household.any(age >= p.non_student)

        everyone = np.ones(person.count, dtype=bool)
        entered_parent = is_parent_of_child_in_spm_unit(person, period, everyone)
        # The age gap isn't Maine's rule. It stands in for a missing entry.
        unit = person.spm_unit
        unnamed_child_age = where(has_parent_ids(person, period), np.inf, age)
        parent_by_age = age - unit.min(unnamed_child_age) >= PARENT_AGE_GAP

        # Section E(2)(b): a pregnant person without a child gets an adult-only
        # grant.
        pregnant_alone = person("is_pregnant", period) & (unit.nb_persons() == 1)
        return lives_without_adult & (entered_parent | parent_by_age | pregnant_alone)
