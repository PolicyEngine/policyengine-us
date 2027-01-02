from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    linked_child_count,
)


class SnapUnderSixCare(Enum):
    NOT_STATED = "Not stated"
    YES = "Responsible for care or claiming the exemption"
    NO = "Not responsible for care or not claiming the exemption"


class snap_under_six_care(Variable):
    value_type = Enum
    possible_values = SnapUnderSixCare
    default_value = SnapUnderSixCare.NOT_STATED
    entity = Person
    definition_period = MONTH
    label = "Student responsible for a child under six for SNAP"
    documentation = (
        "Enter YES for the student providing most care where primary care "
        "is required (Kansas KEESM 2531), or the chosen claimant where one "
        "member may claim (Missouri § 1135.025.00). Utah § 257 allows a "
        "relative. Enter NO to decline only the under-six claim. If everyone "
        "leaves NOT_STATED, nothing changes. An answer counts for the months "
        "entered, and other months are NOT_STATED. In Georgia (§ 3245), only a "
        "parent can claim while a parent of the child lives at home. Enter "
        "the child's parent IDs too. Without an ID naming the student, YES "
        "doesn't displace another student's claim. While one ID is blank in "
        "Georgia, a tax dependent's YES leaves the claim with the parent on "
        "the child's record, even one who enters NO. Without a care answer, "
        "a child under six can identify a parent claimed as a dependent. "
        "See 7 CFR 273.5(b)(8) and (10) and 273.11(d)."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.5#p-273.5(b)(8)",
        "https://content.dcf.ks.gov/ees/KEESM/Current/keesm2530.htm",
        "https://dssmanuals.mo.gov/food-stamps/1135-000-00/1135-025-00/",
    )


def claims_own_child(first, second, claim_order):
    """Which students claim a child of their own, if each child gives one claim.

    `first` and `second` hold, for each child, the rows of the parents who can
    claim that child, or -1. Students who share children form a group. A group
    with a child for each student gives each a claim. In a group that is one
    child short, the student who comes last in `claim_order` goes without.
    """
    count = len(claim_order)
    is_shared = (first >= 0) & (second >= 0)
    first_sharer, second_sharer = first[is_shared], second[is_shared]
    group = np.arange(count)
    while np.any(group[first_sharer] != group[second_sharer]):
        lowest = np.minimum(group[first_sharer], group[second_sharer])
        np.minimum.at(group, first_sharer, lowest)
        np.minimum.at(group, second_sharer, lowest)
    either = np.maximum(first, second)
    children = np.bincount(group[either[either >= 0]], minlength=count)
    has_child = np.isin(np.arange(count), np.concatenate([first, second]))
    students = np.bincount(group[has_child], minlength=count)
    last_rank = np.full(count, -1)
    np.maximum.at(last_rank, group[has_child], claim_order[has_child])
    is_short = (children < students)[group]
    return has_child & ~(is_short & (claim_order == last_rank[group]))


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
        "https://jobs.utah.gov/infosource/eligibilitymanual/200_Program_Eligibility_Requirements/257_Students_in_Institutions_of_Higher_Learning_Food_SNAP.htm",
    )

    def formula(person, period, parameters):
        # Filing role alone cannot identify a parent claimed as a dependent.
        year = period.this_year
        is_parent = person("is_tax_unit_head_or_spouse", year)
        spm_unit = person.spm_unit

        p = parameters(period).gov.usda.snap.student
        spm_unit_ages = spm_unit.members("age_in_month", period)
        young_child_limit = p.child_age_limit.two_parent
        young_child_count = spm_unit.sum(spm_unit_ages < young_child_limit)

        is_full_time_student = person("is_full_time_college_student", year)
        is_higher_ed_student = person("is_snap_higher_ed_student", year)
        state = person.household("state_code_str", period)
        cap = p.child_care_claim_cap
        caps_per_household = cap.per_household[state].astype(bool)
        caps_per_child = cap.per_child[state].astype(bool)
        parents_only = cap.parents_only[state].astype(bool)
        needs_claim = is_higher_ed_student & ~person(
            "meets_snap_non_parent_student_exception", period
        )
        immigration_eligible = person("is_snap_immigration_status_eligible", period)
        care = person("snap_under_six_care", period)
        # Core carries an answer into later months. Count it only when entered.
        answered = reported(person, "snap_under_six_care", period)
        named = answered & (care == SnapUnderSixCare.YES) & is_higher_ed_student
        declines = answered & (care == SnapUnderSixCare.NO)
        dependent_claims = spm_unit.any(
            named & ~is_parent & immigration_eligible & needs_claim
        )

        # Parent ids can show a child's only parent in the SNAP household. An id
        # of 0 means unknown, so this takes both ids: one names an unmarried
        # member of the unit, and the other names nobody in the household.
        parent_1_id = person("parent_1_id", year)
        parent_2_id = person("parent_2_id", year)
        parent_1 = person("co_resident_parent_1_index", year)
        parent_2 = person("co_resident_parent_2_index", year)
        only_parent = max_(parent_1, parent_2)
        unit = spm_unit.reference_entity.members_entity_id
        is_unmarried = (person.marital_unit.nb_persons() == 1) & (
            person.tax_unit.sum(is_parent) == 1
        )
        has_only_parent = (
            (parent_1_id != 0)
            & (parent_2_id != 0)
            & (parent_1_id != parent_2_id)
            & ((parent_1 >= 0) != (parent_2 >= 0))
            & (unit[only_parent] == unit)
            & is_unmarried[only_parent]
        )
        is_young_child = spm_unit_ages < young_child_limit
        is_child = spm_unit_ages < p.child_age_limit.single_parent

        def is_parent_of(children, parent):
            parents = parent[children & (parent >= 0)]
            return np.bincount(parents, minlength=person.count) > 0

        # A child under six can name a caregiver claimed as a dependent.
        # This does not make the caregiver a joint filer or a spouse.
        linked_caregiver = (
            is_parent
            | is_parent_of(is_young_child & (unit[parent_1] == unit), parent_1)
            | is_parent_of(is_young_child & (unit[parent_2] == unit), parent_2)
        )
        # An answer applies only to this unit and month. Under a cap,
        # use links to choose between competing students. Otherwise a
        # link alone does not establish who claims care (KEESM 2531).
        has_choice = spm_unit.any(named | declines)
        competing = spm_unit.sum(linked_caregiver & needs_claim) > 1
        use_links = ~has_choice & (~(caps_per_household | caps_per_child) | competing)
        parent = where(use_links, linked_caregiver, is_parent)
        caregiver_count = spm_unit.sum(parent)

        # Exception 8 takes full-time study and a child under 12 whose only
        # parent in the home is the student (7 CFR 273.5(b)(10)). It doesn't
        # depend on the member order and uses up no claim. Most state limits
        # don't cover it. Kansas's does, but only "when the responsibility is
        # shared" (KEESM 2531).
        single_parent_child = is_child & has_only_parent
        has_unknown_parent = is_child & ((parent_1_id == 0) != (parent_2_id == 0))
        in_missouri = (state == "MO") & caps_per_household
        if np.any(in_missouri & has_unknown_parent):
            # A blank slot cannot name another resident if every possible
            # parent's positive count is exhausted by distinct named children.
            # A shared child cannot establish two separate counts.
            own = person("own_children_in_household", year)
            linked = linked_child_count(person, year)
            youngest = spm_unit.min(where(has_unknown_parent, spm_unit_ages, np.inf))
            possible_parent = (
                is_parent
                | (linked > 0)
                | (own != 0)
                | (spm_unit_ages >= youngest + PARENT_AGE_GAP)
            )
            accounted_for = (own > 0) & (own == linked) & is_unmarried
            shared = (parent_1 >= 0) & (parent_2 >= 0)
            settled = (
                (spm_unit.sum(accounted_for) >= 2)
                & ~person.household.any(shared)
                & ~spm_unit.any(possible_parent & ~accounted_for)
            )
            single_parent_child |= (
                in_missouri
                & has_unknown_parent
                & (only_parent >= 0)
                & (unit[only_parent] == unit)
                & settled
            )
        is_single_parent = is_parent_of(single_parent_child, only_parent)
        # In Georgia a dependent who says YES may be the parent behind a blank id
        # or a relative, who can't claim beside a parent. The recorded parent
        # keeps the claim until the id is entered, so NO has no effect there.
        is_unsettled = (
            parents_only
            & dependent_claims
            & is_young_child
            & has_unknown_parent
            & (unit[only_parent] == unit)
        )
        declines = declines & ~is_parent_of(is_unsettled, only_parent)
        caregiver = (parent | named) & ~declines
        eligible_caregiver = caregiver & immigration_eligible
        claimant = eligible_caregiver & needs_claim
        parent_claimant = parent & immigration_eligible & needs_claim
        is_exempt_parent = parent_claimant & is_full_time_student & is_single_parent
        # A full-time student whose child has one unknown id can be a single parent
        # too. Beside a student whom both ids show as an only parent (full-time, or
        # part-time with a child under six), both are exempt, as without a cap.
        is_only_parent = is_exempt_parent | (
            parent_claimant
            & is_parent_of(is_young_child & has_only_parent, only_parent)
        )
        can_be_single_parent = (
            parent_claimant
            & is_full_time_student
            & is_unmarried
            & is_parent_of(has_unknown_parent, only_parent)
        )
        may_be_single_parent = can_be_single_parent & spm_unit.any(is_only_parent)
        # One child makes one student eligible. So each of these parents takes a
        # child of their own out of the count, a child aged 6 to 11 if there is
        # one. The other children under six are open to the other students.
        is_exempt = is_exempt_parent | may_be_single_parent
        gives_exemption = (
            is_child
            & (has_only_parent | has_unknown_parent)
            & (only_parent >= 0)
            & is_exempt[only_parent]
        )
        uses_young_child = is_parent_of(
            gives_exemption & is_young_child, only_parent
        ) & ~is_parent_of(gives_exemption & ~is_young_child, only_parent)
        open_child_count = young_child_count - spm_unit.sum(uses_young_child)

        # Among equally ranked answers, parents come first. The spouse of a parent whom
        # an id names is a parent or stepparent too (7 CFR 273.5(b)(10)(i)). A
        # child whom no such parent needs is open to any student, except in
        # Georgia: "one student will be exempt for each dependent under age six",
        # which "is not limited to parents of the child" (Utah's section 257).
        can_claim = claimant & ~is_exempt
        row = np.arange(person.count)
        spouse = select(
            [
                person.marital_unit.nb_persons() == 2,
                is_parent & (person.tax_unit.sum(is_parent) == 2),
            ],
            [
                person.marital_unit.sum(row) - row,
                person.tax_unit.sum(row * is_parent) - row,
            ],
            default=-1,
        ).astype(int)

        def is_in_unit(index):
            return (index >= 0) & (unit[index] == unit)

        def parent_who_can_claim(parent, other_parent):
            spouse_of_other = where(other_parent >= 0, spouse[other_parent], -1)
            parent = where(parent >= 0, parent, spouse_of_other)
            is_claimant = is_in_unit(parent) & can_claim[parent]
            return where(is_young_child & is_claimant, parent, -1)

        # An excluded student takes both income and bills out of the unit
        # (7 CFR 273.11(d)). Compare the two choices using each student's
        # income after business costs and the earned income deduction
        # (7 CFR 273.9(b)(1)(ii) and (d)(2)).
        self_employment = person("snap_gross_self_employment_income_person", period)
        unit_self_employment = spm_unit.sum(self_employment)
        share_after_costs = spm_unit(
            "snap_self_employment_income_after_expense_deduction", period
        ) / where(unit_self_employment > 0, unit_self_employment, 1)
        earned_income = (
            person("snap_earned_income_person", period).astype(np.float64)
            + self_employment * share_after_costs
        )
        deductions = parameters(period).gov.usda.snap.income.deductions
        own_income = np.round(
            100
            * (
                earned_income * (1 - deductions.earned_income)
                + person("snap_unearned_income_person", period)
            )
        )
        # Estimate size with the other student out. The actual SNAP unit
        # depends on this exception. A bill entered for the whole family
        # names no payer and doesn't enter the comparison (7 CFR 273.9(d)(6)).
        size = clip(spm_unit.nb_persons() - 1, 1, 6)
        group = person.household("state_group_str", period)
        standard = deductions.standard[group][size]
        before_shelter = max_(own_income - 100 * standard, 0)
        paid = (
            person("rent", year).astype(np.float64) + person("real_estate_taxes", year)
        ) / 12
        shelter = deductions.excess_shelter_expense
        excess = max_(
            np.round(100 * paid) - shelter.income_share_disregard * before_shelter,
            0,
        )
        region = person.household("snap_region_str", period)
        uncapped = spm_unit.any(
            person("is_usda_elderly", year) | person("is_usda_disabled", year)
        )
        allowed = where(uncapped, excess, min_(excess, 100 * shelter.cap[region]))
        net_income = np.round(max_(before_shelter - allowed, 0))
        # If earnings are present but hours are blank, compare income.
        hours = person("weekly_hours_worked_before_lsr", year)
        has_job = (
            (person("employment_income_before_lsr", year) != 0)
            | (person("self_employment_income_before_lsr", year) != 0)
            | (person("sstb_self_employment_income_before_lsr", year) != 0)
        )
        unknown = can_claim & (hours == 0) & has_job

        first = parent_who_can_claim(parent_1, parent_2)
        second = parent_who_can_claim(parent_2, parent_1)
        shared = (first >= 0) & (second >= 0)
        unknown_partner = (
            (is_in_unit(spouse) & unknown[spouse])
            | is_parent_of(shared & unknown[first], second)
            | is_parent_of(shared & unknown[second], first)
        )
        use_hours = cap.main_caregiver[state].astype(bool) & ~(
            unknown | unknown_partner
        )
        priority = np.lexsort(
            (row, own_income, net_income, where(use_hours, hours, 0))
        ).argsort()
        # Without parent ids unmarried students can be single parents or a
        # couple. Only spouses exchange places in the member order then.
        lacks_ids = spm_unit.any(
            is_young_child & (parent_1_id == 0) & (parent_2_id == 0)
        )
        has_claiming_spouse = can_claim & is_in_unit(spouse) & can_claim[spouse]
        comes_after_spouse = priority > priority[spouse]
        place = where(
            has_claiming_spouse,
            where(comes_after_spouse, max_(row, spouse), min_(row, spouse)),
            row,
        )
        stride = person.count + 1
        named_claimant = named & can_claim
        claim_order = person.get_rank(
            spm_unit,
            ~named_claimant * stride + where(lacks_ids, place, priority),
            can_claim,
        )
        claims_own = claims_own_child(first, second, claim_order)
        # Georgia asks that the student is the child's parent, or has parental
        # control "when no parent is present" (section 3245). If both ids of every
        # child under six are known and name a parent in the unit, nobody else can
        # claim there, except a student who can be a single parent: one with a child
        # who has one known id (above), or, if nobody is exempt without a claim, one
        # with a child on the own return who has none. Otherwise another student can
        # be the unknown parent or have parental control. The member order decides
        # between such students.
        has_known_parent_in_unit = (
            (parent_1_id != 0)
            & (parent_2_id != 0)
            & (is_in_unit(parent_1) | is_in_unit(parent_2))
        )
        is_open_to_others = spm_unit.any(is_young_child & ~has_known_parent_in_unit)
        is_other_student = parents_only & can_claim & ~claims_own
        has_child_without_ids = (
            is_full_time_student
            & is_unmarried
            & person.tax_unit.any(is_child & (parent_1_id == 0) & (parent_2_id == 0))
        )
        may_be_parent = can_be_single_parent | (
            has_child_without_ids & ~spm_unit.any(is_exempt)
        )
        # Adults who don't need a claim come last, in member order.
        turn = select(
            [
                named_claimant & claims_own,
                named_claimant & ~is_other_student,
                claims_own,
                can_claim & parent,
                can_claim,
            ],
            [0, 1, 2, 3, 4],
            default=5,
        )
        may_claim = (
            eligible_caregiver
            & ~is_exempt
            & (is_open_to_others | ~is_other_student | may_be_parent)
        )
        # A blank second ID alone does not let a named relative displace
        # the resident parent in Georgia.
        present = is_in_unit(parent_1) | is_in_unit(parent_2)
        open_in_ga = spm_unit.any(is_young_child & ~present)
        may_claim &= ~(named_claimant & ~is_parent & is_other_student & ~open_in_ga)
        claim_rank = person.get_rank(
            spm_unit,
            turn * stride + where(is_other_student, place, claim_order),
            may_claim,
        )
        # A per-household state allows one claim. A per-child state allows one
        # claim for each child under six. No state has both caps on a date.
        claim_limit = where(
            caps_per_household, min_(open_child_count, 1), open_child_count
        )
        # States without a cap keep the uncapped federal reading. The cap
        # counts parents in the assistance unit, and an immigration-
        # ineligible parent is an excluded member outside the unit whose
        # income is prorated (7 CFR 273.11(c)(3); Georgia SNAP manual section
        # 3635). The cap does not reach them, so they keep the per-person
        # reading of 7 U.S.C. 2015(e)(5).
        gets_claim = (
            ~(caps_per_household | caps_per_child)
            | ~immigration_eligible
            | may_be_single_parent
            | (may_claim & (claim_rank < claim_limit))
        )
        # Exception numbers follow 7 U.S.C. 2015(e); 7 CFR 273.5(b) orders
        # them differently (the under-six exception is (b)(8) there).
        # Exception 5; care of children 6-11 without adequate care is not modeled.
        exception_5 = (young_child_count > 0) & gets_claim
        # Exception 8: single parent enrolled full-time, child under 12. One
        # filer stands for a single parent, but not of a child under six when a
        # dependent claims care. A child whose ids name two parents in the unit
        # has no single parent either when one of them claims a child under six.
        two_parents_care = (
            is_in_unit(parent_1)
            & is_in_unit(parent_2)
            & (named[parent_1] | named[parent_2])
            & (young_child_count > 0)
        )
        has_other_carer = two_parents_care | (is_young_child & dependent_claims)
        exception_8 = is_full_time_student & (
            is_single_parent
            | ((caregiver_count == 1) & spm_unit.any(is_child & ~has_other_carer))
        )
        return ((caregiver | may_be_single_parent) & exception_5) | (
            parent & exception_8
        )
