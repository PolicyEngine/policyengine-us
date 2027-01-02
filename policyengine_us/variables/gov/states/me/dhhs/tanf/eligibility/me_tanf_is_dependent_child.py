from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf._relationships import (
    annual_entry,
    reported_caretaker,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
)


def parents_raising_child(person, year, age):
    """Resolve both parents when only they and their child share the home."""
    home = person.household
    first, second = co_resident_parent_indices(person, year)
    both_named = (first >= 0) & (second >= 0)
    linked = linked_child_count(person, year, both_named) > 0
    # With counts alone, both parents must have the same sole possible child.
    counted = (person("own_children_in_household", year) > 0) & (
        age >= home.min(age) + PARENT_AGE_GAP
    )
    # A much older parent might instead be the pupil's own parent.
    close_in_age = (
        home.max(age) - home.min(where(counted, age, np.inf)) < PARENT_AGE_GAP
    )
    inferred = (
        counted
        & (home.sum(counted) == 2)
        & close_in_age
        & ~home.any(counted & person("is_parent_of_filer_or_spouse", year))
        & ~home.any(has_parent_ids(person, year))
    )
    return (home.nb_persons() == 3) & (linked | inferred)


class me_tanf_is_child_in_assistance_unit(Variable):
    value_type = bool
    entity = Person
    label = "Child in the Maine TANF assistance unit"
    documentation = (
        "Student wages count for caretakers, including married parents filing "
        "for a child and two identified parents living alone with their child. "
        "Enter me_tanf_minor_maintains_home when another adult lives there "
        "and the minor maintains the home. A separate return alone does not "
        "identify a relative or exclude an adult from assistance. Without "
        "parent IDs, enter is_parent_of_filer_or_spouse for a pupil's own "
        "parent who is less than 12 years older than the pupil."
    )
    definition_period = MONTH
    defined_for = StateCode.ME
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-06/TANF%20118A%20Rule%20Pages%20%28Clean%29.pdf#page=55",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-06/TANF%20118A%20Rule%20Pages%20%28Clean%29.pdf#page=85",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-06/TANF%20118A%20Rule%20Pages%20%28Clean%29.pdf#page=86",
    )

    def formula(person, period, parameters):
        year = period.this_year
        age = person("age", year)
        oldest = age == person.spm_unit.max(age)
        # Chapter II, E(3)(b): a minor parent who is married, or who doesn't live
        # with an adult relative, maintains the home.
        tax = person.tax_unit
        head = person("is_tax_unit_head", year)
        returns = tax.reference_entity.members_entity_id
        marital = person.marital_unit
        couple = (marital.nb_persons() == 2) & marital.any(head)
        # A minor or someone beside another household's spouse entry can
        # lack a spouse role even when the couple entered their marriage.
        spouse_entered = annual_entry(person, "is_tax_unit_spouse", year)
        roles_supplied = tax("tax_unit_roles_supplied", year)
        partner = (
            couple
            & (marital.min(returns) == marital.max(returns))
            & ~marital("is_couple_inferred_from_ages", year)
            & ~marital.any(person("is_separated", year))
            & ~head
            & ~roles_supplied
            & ~spouse_entered
        )
        spouse = person("is_tax_unit_spouse", year) | partner
        filer = person("is_tax_unit_head_or_spouse", year) | partner
        first, second = co_resident_parent_indices(person, year)
        parent_filer = ((first >= 0) & filer[first] & (returns[first] == returns)) | (
            (second >= 0) & filer[second] & (returns[second] == returns)
        )
        roles = roles_supplied | tax.any(spouse & spouse_entered)
        married = (
            tax.any(head)
            & tax.any(spouse & (roles | couple))
            & ~tax.any(filer & parent_filer)
        )
        files_for_child = (
            filer
            & tax.any(~filer)
            & (married | (tax.any(filer & oldest) & (oldest | ~tax.any(spouse))))
        )
        parent = (
            person("is_parent", year)
            | (person("own_children_in_household", year) > 0)
            | (linked_child_count(person, year) > 0)
        )
        limits = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        # An answer of false decides nothing: the model itself gives it to every
        # minor who lives with an adult, a husband or the other parent included.
        caretaker = (
            (oldest & parent)
            | files_for_child
            | parents_raising_child(person, year, age)
            | (reported_caretaker(person, year) & (age < limits.non_student))
        )
        # A monthly report of part-time school outweighs the year's answer.
        full_time_secondary = (
            person("me_tanf_is_full_time_student", year)
            & person("is_in_secondary_school", year)
            & ~person("me_tanf_part_time_secondary_student", period)
        )
        age_limit = where(full_time_secondary, limits.student, limits.non_student)
        return (age < age_limit) & ~caretaker
