from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)


def meets_wage_floor(pay, hours, minimum_wage):
    # Compare both amounts to the nearest cent, and round half a cent up. Single
    # precision stores hours and pay as slightly more or less than what was
    # entered. Rounding to four decimals recovers a month's hours, and the extra
    # fortieth of a cent covers pay that ends in half a cent.
    hours = np.round(np.asarray(hours, dtype=np.float64), 4)
    floor_cents = np.floor(hours * minimum_wage * 100 + 0.5 + 1e-6)
    pay_cents = np.floor(np.asarray(pay, dtype=np.float64) * 100 + 0.525)
    return (pay > 0) & (pay_cents >= floor_cents)


class co_ccap_child_activity_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Child's caretakers meet the Colorado CCAP activity requirement"
    documentation = (
        "Annual earnings and hours count for every month that has no monthly "
        "report, part-year work included, because annual data don't say which "
        "months were worked. Care also continues between a seasonal worker's "
        "seasons and through at least 13 weeks of job search (8 CCR 1403-1 "
        "3.111(G)(3)(a), 3.112(C)(1)). The county verifies earnings against "
        "hours. Without reported hours, the model takes earnings as work."
    )
    definition_period = MONTH
    defined_for = StateCode.CO
    reference = (
        # PDF pages 1-3, 11, 15, 17-21, 24-25, 30, 35, 37-40, 48
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12277&fileName=8%20CCR%201403-1#page=1",
        # PDF pages 2, 31, 33-37, 39-40, 47-49, 63, 68-72
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=2",
        # PDF pages 14-18
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=11042&fileName=8%20CCR%201403-1#page=14",
        "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-A/part-98/subpart-C/section-98.21#p-98.21(a)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov
        year = period.this_year
        minimum_wage = p.dol.minimum_wage

        wages = person("co_ccap_work_wages", period)
        work_hours = person("co_ccap_work_hours", period)
        profit = person("co_ccap_business_profit", period)
        business_hours = person("co_ccap_business_hours", period)
        verified_work = (
            (work_hours > 0) & meets_wage_floor(wages, work_hours, minimum_wage)
        ) | (
            (business_hours > 0)
            & meets_wage_floor(profit, business_hours, minimum_wage)
        )

        # Annual records stand in for streams without monthly hours. Combined
        # annual hours are an upper bound on each stream's hours.
        earnings = np.sum(
            [
                max_(person(source, year), 0)
                * (
                    work_hours < 0
                    if source == "employment_income"
                    else business_hours < 0
                )
                for source in p.states.co.ccap.activity.earned_income_sources
            ],
            axis=0,
        )
        weeks = person("weeks_worked", year)
        weeks_at_work = where(weeks > 0, min_(weeks, WEEKS_IN_YEAR), WEEKS_IN_YEAR)
        # Pre-response hours avoid a circular labor-supply dependency.
        annual_hours = person("weekly_hours_worked_before_lsr", year) * weeks_at_work
        annual_work = meets_wage_floor(earnings, annual_hours, minimum_wage)
        works = verified_work | annual_work

        studies = person("co_ccap_in_eligible_education", year) & (
            person("co_ccap_education_weeks_remaining", period) != 0
        )
        other = person("co_ccap_other_activity", period)
        allowed_treatment = p.states.co.ccap.activity.substance_use_treatment
        other_activity = (other != other.possible_values.NONE) & (
            (other != other.possible_values.SUBSTANCE_USE_TREATMENT) | allowed_treatment
        )
        present = ~person("is_incarcerated", period)
        active = present & (works | studies | other_activity)
        # Being incapable of self-care stands in for a medical statement that
        # nobody entered.
        incapacitated = person("co_ccap_incapacitated", period) | person(
            "is_incapable_of_self_care", year
        )
        blocking = present & ~active & ~incapacitated

        caretakers_active = child_caretakers_meet_activity(
            person, year, active, blocking, p.states.co.ccap.age_limit
        )
        child_welfare = person("co_ccap_child_welfare_activity_waiver", period)
        stabilization = person.spm_unit("co_ccap_homelessness_stabilization", period)
        return caretakers_active | child_welfare | stabilization


def child_caretakers_meet_activity(person, year, active, blocking, child_age_limit):
    # Attribute activity to the child even across SPM units.
    first, second = co_resident_parent_indices(person, year)
    linked = (first >= 0) | (second >= 0)
    linked_active = ((first >= 0) & active[first]) | ((second >= 0) & active[second])
    linked_blocking = ((first >= 0) & blocking[first]) | (
        (second >= 0) & blocking[second]
    )

    # Fall back to co-resident filers. With no filer, infer a sole teen
    # caretaker only when one older member can be distinguished from the child.
    home = person.household.members_entity_id
    row = np.arange(person.count)
    filer = person("is_tax_unit_head_or_spouse", year)
    age = person("age", year)
    child = person("is_child", year)
    has_filer = np.zeros(person.count, dtype=bool)
    filer_active = np.zeros_like(has_filer)
    filer_blocking = np.zeros_like(has_filer)
    teen_count = np.zeros(person.count, dtype=int)
    teen_active = np.zeros_like(has_filer)
    for member in group_member_indices(person.tax_unit):
        co_resident = (member >= 0) & (member != row) & (home[member] == home)
        claims = co_resident & filer[member]
        teen = (
            co_resident
            & (age[member] >= child_age_limit)
            & child[member]
            & (age[member] > age)
        )
        has_filer |= claims
        filer_active |= claims & active[member]
        filer_blocking |= claims & blocking[member]
        teen_count += teen
        teen_active |= teen & active[member]

    unlinked = where(
        has_filer, filer_active & ~filer_blocking, (teen_count == 1) & teen_active
    )
    # When the child names one parent at home, that parent's spouse in the same
    # home is the second caretaker, whatever return either one files. The
    # marital unit shows the marriage. Sharing the parent's tax return doesn't
    # make another adult a caretaker.
    parent = where(first >= 0, first, second)
    sole_parent = (first >= 0) ^ (second >= 0)
    marital_unit = person.marital_unit.members_entity_id
    for member in group_member_indices(person.household):
        spouse = (
            sole_parent
            & (member >= 0)
            & (member != row)
            & (member != parent)
            & (marital_unit[member] == marital_unit[parent])
        )
        linked_active |= spouse & active[member]
        linked_blocking |= spouse & blocking[member]
    return where(linked, linked_active & ~linked_blocking, unlinked)
