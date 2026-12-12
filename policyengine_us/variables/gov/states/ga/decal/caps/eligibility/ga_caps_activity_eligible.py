from policyengine_us.model_api import *


class ga_caps_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Georgia CAPS based on activity requirements"
    definition_period = MONTH
    defined_for = StateCode.GA
    reference = (
        # PDF pages 33-34
        "https://caps.decal.ga.gov/assets/downloads/CAPS/0-CAPS_Policy-Manual.pdf#page=33",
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
        all_heads_meet = ~spm_unit.any(is_head_or_spouse & ~individually_eligible)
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
