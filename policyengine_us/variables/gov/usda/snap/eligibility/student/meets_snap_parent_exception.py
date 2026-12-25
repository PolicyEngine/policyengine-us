from policyengine_us.model_api import *


class meets_snap_parent_exception(Variable):
    value_type = bool
    entity = Person
    label = "Meets SNAP student parent exception"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/7/2015#e_5",
        "https://www.law.cornell.edu/uscode/text/7/2015#e_8",
        "https://www.law.cornell.edu/cfr/text/7/273.5",
        "https://www.law.cornell.edu/cfr/text/7/273.11#c_3",
        "https://dssmanuals.mo.gov/food-stamps/1135-000-00/1135-025-00/",
        "https://pamms.dhs.ga.gov/dfcs/snap/3245/",
        "https://pamms.dhs.ga.gov/dfcs/snap/3635/",
    )

    def formula(person, period, parameters):
        # Heads/spouses and the SPM unit remain proxies for caregivers and
        # the SNAP household; actual care relationships are not observed.
        year = period.this_year
        is_parent = person("is_tax_unit_head_or_spouse", year)
        spm_unit = person.spm_unit
        parent_count = spm_unit.sum(is_parent)

        p = parameters(period).gov.usda.snap.student
        spm_unit_ages = spm_unit.members("age_in_month", period)
        young_child_limit = p.child_age_limit.two_parent
        young_child_count = spm_unit.sum(spm_unit_ages < young_child_limit)
        has_child_under_single_parent_limit = spm_unit.any(
            spm_unit_ages < p.child_age_limit.single_parent
        )

        is_full_time_student = person("is_full_time_college_student", year)
        is_higher_ed_student = person("is_snap_higher_ed_student", year)
        state = person.household("state_code_str", period)
        cap = p.child_care_claim_cap
        caps_per_household = cap.per_household[state].astype(bool)
        caps_per_child = cap.per_child[state].astype(bool)
        needs_claim = is_higher_ed_student & ~person(
            "meets_snap_non_parent_student_exception", period
        )
        # Allocate to students needing this exception, then member order.
        # This is a modeling assumption, not a determination of actual care.
        immigration_eligible = person("is_snap_immigration_status_eligible", period)
        eligible_caregiver = is_parent & immigration_eligible
        claim_rank = person.get_rank(
            spm_unit, where(needs_claim, 0, 1), eligible_caregiver
        )
        # A per-household state allows one claim. A per-child state allows one
        # claim for each child under six. No state has both caps on a date.
        claim_limit = where(caps_per_household, 1, young_child_count)
        # States without a cap keep the uncapped federal reading. The cap
        # counts parents in the assistance unit, and an immigration-
        # ineligible parent is an excluded member outside the unit whose
        # income is prorated (7 CFR 273.11(c)(3); Georgia SNAP manual section
        # 3635). The cap does not reach them, so they keep the per-person
        # reading of 7 U.S.C. 2015(e)(5).
        gets_claim = (
            ~(caps_per_household | caps_per_child)
            | ~immigration_eligible
            | (eligible_caregiver & (claim_rank < claim_limit))
        )
        # Exception numbers follow 7 U.S.C. 2015(e); 7 CFR 273.5(b) orders
        # them differently (the under-six exception is (b)(8) there).
        # Exception 5; care of children 6-11 without adequate care is not modeled.
        exception_5 = (young_child_count > 0) & gets_claim
        # Exception 8: single parent enrolled full-time, child under 12.
        exception_8 = (
            (parent_count == 1)
            & has_child_under_single_parent_limit
            & is_full_time_student
        )
        return is_parent & (exception_5 | exception_8)
