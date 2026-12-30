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


class ga_caps_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Georgia CAPS based on activity requirements"
    definition_period = MONTH
    defined_for = StateCode.GA
    reference = (
        # PDF page 33 lists activities and page 34 gives the two-parent rule.
        "https://caps.decal.ga.gov/assets/downloads/CAPS/0-CAPS_Policy-Manual.pdf#page=33",
        # CAPS/00-6, revised May 15, 2020, PDF page 5, 6.8.1.6-7.
        "https://web.archive.org/web/20201124070132id_/https://caps.decal.ga.gov/assets/downloads/CAPS/06-CAPS_Policy-Eligibility%20Requirements.pdf#page=5",
        # PDF pages 2, 8
        "https://caps.decal.ga.gov/assets/downloads/CAPS/07-CAPS_Policy-Priority%20Groups.pdf#page=2",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.decal.caps.activity_requirements
        person = spm_unit.members
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        # Use pre-labor-supply-response hours to avoid a CAPS → net income →
        # labor supply response → hours → CAPS circularity (mirrors SNAP).
        hours_worked = person("weekly_hours_worked_before_lsr", period.this_year)
        meets_work_requirement = hours_worked >= p.weekly_hours
        # Per Policy Manual §6.8.1.1, the student exemption applies to parents
        # age 20 or younger; parents 21+ get a 2x credit-hour conversion but
        # must still meet the 24-hour weekly total. We don't track credit hours
        # or distinguish the student-age cap at the moment, so any full-time
        # student is treated as exempt.
        is_student = person("is_full_time_student", period.this_year)
        is_disabled = person("is_disabled", period.this_year)
        # Policy Manual 6.8.1.7 and 6.8.1.8: each parent in a two-parent family unit
        # must meet the requirement, except that when one parent is disabled and
        # cannot provide care, care rests on the other parent's eligibility alone.
        # A second parent here is an adult a child in care names alongside
        # a filer or spouse in the same family. A childless teenager under
        # 18 who files alone is not a parent.
        # So a parent with a disability is excused only when another parent of the
        # family's children meets the requirement; a single parent gets no
        # exception. ga_caps_is_parent decides who is a parent: a relative who
        # files alone, such as a grandparent, is not one. is_disabled stands in for
        # "disabled and cannot provide care for the child".
        # 6.8.1.8 speaks of "the non-disabled parent". Where both parents have a
        # disability and one of them still meets the requirement, we read the
        # exception as resting on that parent's eligibility too, so the family
        # passes. A narrower reading would require the parent who meets it to have
        # no disability.
        meets_own_activity = meets_work_requirement | is_student
        is_parent = person("ga_caps_is_parent", period)
        other_parent_meets = spm_unit.project(
            spm_unit.any(is_parent & meets_own_activity)
        )
        individually_eligible = meets_own_activity | (is_disabled & other_parent_meets)
        year = period.this_year
        fails = is_head_or_spouse & ~individually_eligible
        # Policy CAPS/00-6 has asked each of two parents since July 2, 2018 at the
        # latest. The model applies it to the whole month.
        if (period.start.year, period.start.month) >= (2018, 7):
            family_child = person("ga_caps_eligible_child", period) & ~person(
                "is_in_foster_care", period
            )
            second_parent = _second_parents(
                spm_unit, year, family_child, is_head_or_spouse
            )
            # These entries leave open whether a second parent meets the
            # requirement: study without a course load, pay without hours, and a
            # disability entered in another way than is_disabled.
            studies = (
                person("is_full_time_college_student", year)
                | person("is_part_time_college_student", year)
                | person("is_in_secondary_school", year)
            )
            has_pay = (
                (person("employment_income_before_lsr", year) > 0)
                | (person("self_employment_income_before_lsr", year) != 0)
                | (person("sstb_self_employment_income_before_lsr", year) != 0)
            )
            unsettled = (
                studies
                | (has_pay & (hours_worked == 0))
                | person("is_permanently_and_totally_disabled", year)
            )
            fails = (fails & ~_childless_teens(spm_unit, year, is_head_or_spouse)) | (
                second_parent & ~individually_eligible & ~unsettled
            )
        all_heads_meet = ~spm_unit.any(fails)
        meets_ccdf = spm_unit("meets_ccdf_activity_test", period.this_year)
        # CAPS/00-7, 7.13 waives the requirement for parents in Grandparents Raising
        # Grandchildren. Foster parents of children in DFCS custody need not meet it
        # either (7.5), but those children form family units of one, which
        # ga_caps_eligible serves apart from this test. The Child Protective
        # Services waiver in 7.4 is discretionary ("may be waived"), so
        # meets_ccdf_activity_test carries it as an input.
        grandparents_raising_grandchildren = spm_unit(
            "ga_caps_grandparents_raising_grandchildren", period
        )
        return all_heads_meet | meets_ccdf | grandparents_raising_grandchildren
