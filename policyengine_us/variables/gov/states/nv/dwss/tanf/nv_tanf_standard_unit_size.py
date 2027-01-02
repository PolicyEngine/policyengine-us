from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.nv.dwss.tanf.income.nv_tanf_gross_earned_income import (
    NVTANFSupportStatus,
    RELATIVE_AGE_GAP,
    nv_tanf_identified_parent,
    nv_tanf_on_ssi,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
)


class nv_tanf_meets_immigration_requirement(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Nevada TANF immigration requirement"
    definition_period = MONTH
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/home/features/Chapter_A_1000_12-15-15.pdf#page=2",
        "https://www.govinfo.gov/content/pkg/PLAW-118publ42/html/PLAW-118publ42.htm",
    )
    documentation = (
        "Use the month-end list from May 2015, including Compact residents "
        "for all of March 2024. An explicit annual true or false takes "
        "precedence over that person's status. Only blanks use the list."
    )

    def formula(person, period, parameters):
        return person("is_citizen_or_legal_immigrant", period.this_year)

    def formula_2015_05_01(person, period, parameters):
        year = period.this_year
        p = parameters(period.stop).gov.dhs.immigration
        # Core stores citizen for blanks when another person supplies a status.
        status = where(
            reported(person, "immigration_status", year),
            person("immigration_status", year).decode_to_str(),
            person("immigration_status_str", year).decode_to_str(),
        )
        qualifies = (status == "CITIZEN") | np.isin(
            status, p.qualified_noncitizen_status
        )
        # Core stores false for blanks when another person supplies an answer.
        return where(
            reported(person, "is_citizen_or_legal_immigrant", year),
            person("is_citizen_or_legal_immigrant", year),
            qualifies,
        )


class nv_tanf_standard_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Nevada TANF unit size for the need and payment standards"
    documentation = (
        "Use the same person-level immigration decision as eligibility. "
        "The minimum of one applies only to the standards tables. "
        "From November 2024, exclude people receiving SSI, except a grandparent "
        "or another relative who raises the children without a parent. "
        "From April 2025, the separate non-parent payment allowance uses "
        "the number of eligible children instead of this size. "
        "From November 2024, before a birth, count only the pregnant woman "
        "if the family has no child, in the case or outside it, and nobody else "
        "in the case has counted income, before any deduction."
    )
    definition_period = MONTH
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/home/features/Chapter_A_1000_12-15-15.pdf#page=2",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/eligibility--payments/chapter-a_1000.pdf#page=2",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/ep-manual-section-a/chapter-a-600-budgeting-ada-8.2025.pdf#page=3",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-300--household-determination-nov-2024-ada.pdf#page=3",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-300--household-determination-nov-2024-ada.pdf#page=5",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-300--household-determination-nov-2024-ada.pdf#page=6",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-300--household-determination-nov-2024-ada.pdf#page=26",
    )
    # No defined_for: it would give units in other states a size of zero, and the
    # standards tables, which are read for every unit, start at size one.

    def formula(spm_unit, period, parameters):
        return spm_unit("spm_unit_size", period.this_year)

    def formula_2015_05_01(spm_unit, period, parameters):
        year = period.this_year
        person = spm_unit.members
        meets_requirement = person("nv_tanf_meets_immigration_requirement", period)
        # A-630.1.2: the income of members who don't meet the citizenship
        # requirement counts in full, but their needs are not included.
        outside = person("nv_tanf_exclude_outside_earnings", period)
        # Keep the sole caregiver in the size, including before April 2025.
        other_adult = nv_tanf_has_other_adult_or_parent(spm_unit, period, parameters)
        # One mask holds every reason, so nobody is taken off the size twice.
        excluded = ~meets_requirement | (outside & spm_unit.project(other_adult))
        # A-630.1.1 leaves out a child who isn't in the case, for example on SSI.
        limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit.non_student
        minor = each_age_in_month(person, period) < limit
        excluded |= minor & ~person("nv_tanf_is_assistance_unit_member", period)
        on_ssi = nv_tanf_on_ssi(person, period)
        if period.start >= (2024, 11, 1):
            # A-332, item 1: a relative on SSI is only the payee. Before April
            # 2025 the payment still uses this size with the caregiver included.
            raises = nv_tanf_relative_raises_children(
                person, period, parameters, for_size=True
            )
            excluded |= on_ssi & ~raises
            # A-322: before the birth only the needs of the pregnant woman count.
            pregnant = person("is_pregnant", year)
            income = person("nv_tanf_gross_earned_income", period) + person(
                "tanf_gross_unearned_income", period
            )
            # How a husband's or partner's income counts isn't settled here, so a
            # home in which somebody else has income, before any deduction, keeps
            # its size.
            others_income = ~pregnant & ~outside & ~on_ssi & (income != 0)
            only_unborn = nv_tanf_rests_on_pregnancy(spm_unit, period, parameters)
            only_unborn = only_unborn & ~spm_unit.any(others_income)
            excluded |= spm_unit.project(only_unborn) & ~pregnant
        size = spm_unit("spm_unit_size", year) - spm_unit.sum(excluded)
        # The standards tables start at size one.
        return max_(size, 1)


def nv_tanf_rests_on_pregnancy(spm_unit, period, parameters):
    """Whether somebody is pregnant and no child lives in the home."""
    person = spm_unit.members
    year = period.this_year
    # A-330, item 7: parents stay in the case if their only child is outside it
    # because of SSI.
    child = nv_tanf_is_child(person, period, parameters)
    return spm_unit.any(person("is_pregnant", year)) & ~spm_unit.any(child)


def nv_tanf_is_child(person, period, parameters):
    # A-323: presume full-time attendance unless the pupil reports otherwise.
    year = period.this_year
    full_time = where(
        reported(person, "is_full_time_student", year),
        person("is_full_time_student", year),
        True,
    )
    pupil = (
        person("is_in_secondary_school", year) | person("is_in_k12_school", year)
    ) & full_time
    limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    # Another home's entry for age_in_month leaves everybody else at zero.
    age = each_age_in_month(person, period)
    return age < where(pupil, limit.student, limit.non_student)


def nv_tanf_reports_no_children(person, period):
    year = period.this_year
    return reported(person, "own_children_in_household", year) & (
        person("own_children_in_household", year) == 0
    )


def nv_tanf_relative_raises_children(person, period, parameters, *, for_size=False):
    """Whether somebody is a relative who raises the children without a parent.

    Nobody has to enter how an adult is related to a child. So the age decides,
    unless nv_tanf_support_status, parent ids or a count of own children do.
    """
    age = each_age_in_month(person, period)
    child = nv_tanf_is_child(person, period, parameters)
    years_older = age - person.spm_unit.min(where(child, age, np.inf))
    status = person("nv_tanf_support_status", period)
    relative_by_status_or_age = (status == NVTANFSupportStatus.OUTSIDE_NO_DUTY) | (
        years_older >= RELATIVE_AGE_GAP
    )
    identified_parent = nv_tanf_identified_parent(person, period)
    # A minor can be a parent too. Missing counts cannot rule that out.
    year = period.this_year
    no_children = nv_tanf_reports_no_children(person, period)
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    complete = (first != 0) & (second != 0) & (first != second)
    # A-332(1b): two absent parents for every child establish that the
    # adult on SSI is a payee even below the imputed grandparent age gap.
    parent_1, parent_2 = co_resident_parent_indices(person, period)
    absent = complete & (parent_1 < 0) & (parent_2 < 0)
    has_child = person.spm_unit.any(child)
    all_absent = has_child & ~person.spm_unit.any(child & ~absent)
    # A-332(1): one or more SSI payees can qualify at any age gap.
    on_ssi = nv_tanf_on_ssi(person, period)
    caregivers = has_child & ~person.spm_unit.any(~child & ~(on_ssi & no_children))
    relative = relative_by_status_or_age | ((all_absent | caregivers) & on_ssi)
    relative &= ~child & ~identified_parent
    # Only a child with an open parent slot can have an unnamed parent here.
    unresolved_child = child & ~complete
    years_older_unresolved = age - person.spm_unit.min(
        where(unresolved_child, age, np.inf)
    )
    may_be_parent = (
        ~relative & (years_older_unresolved >= PARENT_AGE_GAP) & ~no_children
    )
    relative &= ~person.spm_unit.any(identified_parent)
    if for_size:
        # With a possible minor parent, keep a relative only if outside
        # or at least 45 years older than every possible minor parent,
        # and only if no other adult without SSI is in the case.
        adult_age = parameters(
            period
        ).gov.hhs.tanf.cash.eligibility.age_limit.non_student
        possible_adult = person.spm_unit.any(may_be_parent & (age >= adult_age))
        no_duty = status == NVTANFSupportStatus.OUTSIDE_NO_DUTY
        oldest_possible = person.spm_unit.max(where(may_be_parent, age, -np.inf))
        far_older = age - oldest_possible >= RELATIVE_AGE_GAP
        in_case_adult = person.spm_unit.any(~child & ~on_ssi & ~no_duty)
        keep_size = (
            relative_by_status_or_age
            & (no_duty | far_older)
            & ~possible_adult
            & ~in_case_adult
        )
        return relative & (keep_size | ~person.spm_unit.any(may_be_parent))
    return relative & ~person.spm_unit.any(may_be_parent)


def nv_tanf_has_other_adult_or_parent(spm_unit, period, parameters):
    person = spm_unit.members
    outside = person("nv_tanf_exclude_outside_earnings", period)
    adult_age = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit.non_student
    adult = each_age_in_month(person, period) >= adult_age
    child = person("nv_tanf_is_dependent_child", period)
    parent = person("nv_tanf_is_obligated_parent", period)
    # A-332: a relative on SSI reporting no own children is also a payee.
    # An identified parent still rules out the caregiver ceiling.
    member = person("nv_tanf_is_assistance_unit_member", period)
    payee = (~member & person("nv_tanf_meets_immigration_requirement", period)) | (
        nv_tanf_on_ssi(person, period) & nv_tanf_reports_no_children(person, period)
    )
    return spm_unit.any(~outside & ((adult & ~child & ~payee) | parent))
