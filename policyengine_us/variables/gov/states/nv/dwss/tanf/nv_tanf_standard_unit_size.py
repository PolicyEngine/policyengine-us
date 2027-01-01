from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.nv.dwss.tanf.income.nv_tanf_gross_earned_income import (
    nv_tanf_on_ssi,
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
        "From November 2024, exclude people receiving SSI. "
        "From that month, before a birth, count only the pregnant woman "
        "if the family has no child, in the case or outside it, and nobody else "
        "has income, before any deduction."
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
        # Keep the sole caregiver until the C-140 relative rate is modeled.
        other_adult = nv_tanf_has_other_adult_or_parent(spm_unit, period, parameters)
        # One mask holds every reason, so nobody is taken off the size twice.
        excluded = ~meets_requirement | (outside & spm_unit.project(other_adult))
        # A-630.1.1 leaves out a child who isn't in the case, for example on SSI.
        limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit.non_student
        minor = person("age_in_month", period) < limit
        excluded |= minor & ~person("nv_tanf_is_assistance_unit_member", period)
        on_ssi = nv_tanf_on_ssi(person, period)
        excluded |= on_ssi
        if period.start >= (2024, 11, 1):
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
    # A-323: a child is under 18, or 18 and in high school. A-330, item 7: parents
    # stay in the case if their only child is outside it because of SSI.
    pupil = person("is_in_secondary_school", year) | person("is_in_k12_school", year)
    limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    age_limit = where(pupil, limit.student, limit.non_student)
    child = person("age_in_month", period) < age_limit
    return spm_unit.any(person("is_pregnant", year)) & ~spm_unit.any(child)


def nv_tanf_has_other_adult_or_parent(spm_unit, period, parameters):
    person = spm_unit.members
    outside = person("nv_tanf_exclude_outside_earnings", period)
    adult_age = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit.non_student
    adult = person("age_in_month", period) >= adult_age
    child = person("nv_tanf_is_dependent_child", period)
    parent = person("nv_tanf_is_obligated_parent", period)
    # A-332: a nonmember who meets the citizenship requirement is another payee.
    # One who doesn't meet it may be the child's parent.
    member = person("nv_tanf_is_assistance_unit_member", period)
    payee = ~member & person("nv_tanf_meets_immigration_requirement", period)
    return spm_unit.any(~outside & ((adult & ~child & ~payee) | parent))
