from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


def _second_parents(spm_unit, year, child, asked):
    """Adults whom a child in care names as a parent beside one who is asked.

    Both of the child's parent ids must name people of this family. A count
    of own children names nobody, and one id alone shows no second parent.
    """
    person = spm_unit.members
    units = spm_unit.members_entity_id
    named = np.zeros(person.count, dtype=bool)
    first, second = co_resident_parent_indices(person, year)
    for own, other in ((first, second), (second, first)):
        pair = child & (own >= 0) & (other >= 0)
        pair = pair & (units[own] == units) & (units[other] == units)
        pair = pair & asked[other]
        named[own[pair]] = True
    return named & ~asked & ~person("is_child", year)


def _childless_teens(spm_unit, year, asked):
    """People under 18 who file alone and have no child.

    They are left out only if somebody else in the family is asked.
    """
    person = spm_unit.members
    has_child = (
        person("is_parent", year)
        | (person("own_children_in_household", year) > 0)
        | (linked_child_count(person, year) > 0)
    )
    files_alone = person.tax_unit.nb_persons() == 1
    teen = asked & person("is_child", year) & files_alone & ~has_child
    return teen & person.spm_unit.any(asked & ~teen)


class wi_shares_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Wisconsin Shares activity eligible"
    definition_period = MONTH
    defined_for = StateCode.WI
    reference = (
        "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=18",
        "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=35",
        "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=44",
        "https://dcf.wisconsin.gov/wisconsin-shares/wisconsin-shares-handbook-july-2026#page=128",
        "https://docs.legis.wisconsin.gov/statutes/statutes/49/III/155/1m/a",
    )

    def formula(spm_unit, period, parameters):
        # Every parent in the assistance group must participate in an approved
        # activity for child care to be needed (Sections 4.8 and 5.1).
        # A second parent is an adult the child names alongside a filer
        # or spouse in the family. A childless teen filing alone is not one.
        person = spm_unit.members
        is_head_or_spouse = person(
            "is_tax_unit_head_or_spouse", period.this_year
        ) & ~person("wi_shares_is_outside_group", period)
        in_approved_activity = person("wi_shares_parent_in_approved_activity", period)
        has_head_or_spouse = spm_unit.sum(is_head_or_spouse) >= 1
        year = period.this_year
        fails = is_head_or_spouse & ~in_approved_activity
        # Handbook section 16.3 in this wording since November 1, 2024.
        if (period.start.year, period.start.month) >= (2024, 11):
            child = person("wi_shares_eligible_child", period)
            second_parent = _second_parents(spm_unit, year, child, is_head_or_spouse)
            # Study that is_full_time_student doesn't show, and a disability that
            # can bring the medical exemption of section 5.2, keep a second parent
            # from failing.
            unsettled = (
                person("is_full_time_college_student", year)
                | person("is_part_time_college_student", year)
                | person("is_in_secondary_school", year)
                | person("is_disabled", year)
                | person("is_permanently_and_totally_disabled", year)
            )
            fails = (fails & ~_childless_teens(spm_unit, year, is_head_or_spouse)) | (
                second_parent & ~in_approved_activity & ~unsettled
            )
        all_covered = ~spm_unit.any(fails)
        modeled_eligible = has_head_or_spouse & all_covered
        # Fall back to the CCDF activity-test input for approved activities
        # not individually modeled, such as FSET job search or work
        # experience, Learnfare, and a temporary break from an approved
        # activity of up to three months (Section 5.1; Wis. Stat.
        # § 49.155(1m)(a)6.).
        meets_ccdf = spm_unit("meets_ccdf_activity_test", period.this_year)
        return modeled_eligible | meets_ccdf
