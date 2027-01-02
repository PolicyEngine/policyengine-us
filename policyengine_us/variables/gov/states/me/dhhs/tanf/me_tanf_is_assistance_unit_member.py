from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf._relationships import (
    spouse_in_unit,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    is_parent_of_child_in_spm_unit,
)


class me_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Maine TANF assistance group"
    definition_period = MONTH
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=31",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=33",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=34",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-06/TANF%20118A%20Rule%20Pages%20%28Clean%29.pdf#page=87",
    )
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        return np.ones(person.count, dtype=bool)

    def formula_2019_10_01(person, period, parameters):
        # Rule 118A, II F(1)(c) and Rule 124A, II F(1)(a). The child-only
        # chart starts in October 2019. An adult sibling can care for a
        # child when their parent is outside the grant (Rule 124A II E(2)).
        # SSI receipt can be reported even with a zero award.
        member = ~(
            ~person("me_tanf_immigration_eligible_person", period)
            | person("receives_ssi", period)
            | (person("ssi", period) > 0)
            | person("me_tanf_excluded_from_assistance_group", period)
        )
        year = period.this_year
        units = person.spm_unit.reference_entity.members_entity_id
        couples = person.marital_unit.reference_entity.members_entity_id
        with_parent = np.zeros(person.count, dtype=bool)
        parent_at_home = np.zeros(person.count, dtype=bool)
        parent_in_couple = np.zeros(person.count, dtype=bool)
        child_in_other_unit = np.zeros(person.count, dtype=bool)
        for parent in co_resident_parent_indices(person, year):
            linked = parent >= 0
            parent_at_home |= linked
            same_unit = units[parent] == units
            with_parent |= linked & same_unit & member[parent]
            child_in_other_unit[parent[linked & ~same_unit]] = True
            parent_in_couple |= linked & (couples[parent] == couples)

        # Rule 124A II A(2). A grown child living with a participating
        # parent must still meet the age and school tests to count as a child.
        limit = parameters(period).gov.states.me.dhhs.tanf.dependent_child_age_limit
        age = person("age_in_month", period)
        adult = age >= limit.non_student
        # II A(2). A child who ages out during the year can lack parent IDs.
        # Use the same monthly membership for grant size and counted income.
        # Leave ambiguous adults who started the year as adults alone.
        started_minor = each_age_in_month(person, year.first_month) < limit.non_student
        filer = person("is_tax_unit_head_or_spouse", year)
        # A blank school answer alone does not establish that a pupil left.
        left_school = (
            (
                reported(person, "is_in_secondary_school", year)
                & ~person("is_in_secondary_school", year)
            )
            | person("me_tanf_part_time_secondary_student", period)
            | (
                reported(person, "is_full_time_student", year)
                & ~person("is_full_time_student", year)
            )
        )
        has_ids = has_parent_ids(person, year)
        first = person("parent_1_id", year)
        second = person("parent_2_id", year)
        open_id = (first == 0) | (second == 0) | (first == second)
        dependent = person("me_tanf_is_dependent_child", period)
        # A single absent parent's ID leaves the other parent unknown.
        candidate = dependent & open_id & ~parent_at_home
        youngest_unlinked = person.spm_unit.min(where(candidate, age, np.inf))
        own_children = person("own_children_in_household", year)
        none_here = reported(person, "own_children_in_household", year) & (
            own_children == 0
        )
        # A household filled entirely with zeros gives no individual evidence.
        none_here = none_here & person.household.any(~none_here)
        aging_out = (
            started_minor
            & left_school
            & ~filer
            & ~has_ids
            & (none_here | (age - youngest_unlinked < PARENT_AGE_GAP))
            & person.spm_unit.any(member & adult & filer)
        )
        grown = (with_parent | aging_out) & adult
        if not np.any(grown):
            return member

        # Siblings can share an absent parent. Check each possible child
        # separately, including those on another grant in the same home.
        inferred = np.zeros(person.count, dtype=bool)
        for other in household_member_indices(person):
            sibling = (
                (first != 0) & ((first == first[other]) | (first == second[other]))
            ) | ((second != 0) & ((second == first[other]) | (second == second[other])))
            inferred |= (
                (other >= 0)
                & candidate[other]
                & ~sibling
                & (age - age[other] >= PARENT_AGE_GAP)
            )
        parent_here = (
            is_parent_of_child_in_spm_unit(person, year, has_ids)
            | child_in_other_unit
            | (own_children > 0)
            | (~none_here & person("is_parent", year) & inferred)
        )
        # Default marital units can pair a parent and an adult child.
        home = person.household.reference_entity.members_entity_id
        couple = person.marital_unit
        spouse_here = (
            (couple.nb_persons() == 2)
            & (couple.min(home) == couple.max(home))
            & ~parent_in_couple
        )
        return member & (
            ~grown | dependent | parent_here | person("is_pregnant", year) | spouse_here
        )


def counts_income(person, period):
    """Rule 120A IV C and E(4) also count an excluded non-SSI spouse."""
    member = person("me_tanf_is_assistance_unit_member", period)
    excluded = person("me_tanf_excluded_from_assistance_group", period)
    if not np.any(excluded & ~member):
        return member

    # Deem only between two spouses who live in this home.
    return member | (
        excluded
        & ~person("receives_ssi", period)
        & (person("ssi", period) <= 0)
        & spouse_in_unit(person, period, member)
    )
