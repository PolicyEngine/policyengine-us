from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.ccap.co_ccap_in_eligible_education import (
    in_eligible_education,
)
from policyengine_us.variables.gov.states.co.ccap.co_ccap_parameter_instant import (
    co_ccap_parameter_instant,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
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
        "hours. For a job and a business, enter co_ccap_work_hours, "
        "co_ccap_work_wages, co_ccap_business_hours and co_ccap_business_profit "
        "each month to test each activity separately. With only combined "
        "hours and partnership profit but no separate self-employment earnings, "
        "the model compares wages with the minimum for all reported hours. "
        "If hours or weeks are missing or annual earnings show both wages "
        "and self-employment, the model accepts positive earnings as work. "
        "A partner's profit without partnership_self_employment_net_earnings "
        "shows work only if weekly hours are entered and the person has no job. "
        "With both entries the larger one is the pay. "
        "If a child's parent IDs are missing or name only one parent, "
        "own_children_in_household can show who a parent is. "
        "Beside an active caretaker, a disability excuses a second one in "
        "a month without an entry of co_ccap_incapacitated."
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

    # The earned-income series starts in 2020 (December 2019 rules).
    # Earlier reviews retain the historical child tests.
    default_value = True

    def formula_2020(person, period, parameters):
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

        # Annual records stand in for streams without monthly hours.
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
        # Without weeks, low pay for a year points to work in part of it. One
        # figure for the hours of a job and a business doesn't say how they
        # divide. Either way the hours of this pay are unknown, so take zero.
        job = (person("employment_income", year) > 0) | (work_hours > 0)
        business = business_hours > 0
        for source in p.states.co.ccap.activity.earned_income_sources:
            if source != "employment_income":
                business = business | (person(source, year) != 0)
        # A partner's profit alone doesn't show work. Box 14 of the Schedule K-1
        # does, and so do weekly hours that no job explains.
        # The pay is then the profit, or box 14 if that is more.
        # Pre-response hours avoid a circular labor-supply dependency.
        weekly_hours = person("weekly_hours_worked_before_lsr", year)
        box_14 = person("partnership_self_employment_net_earnings", year)
        partner = (box_14 != 0) | ((weekly_hours > 0) & ~job)
        profit_share = person("partnership_income", year) - max_(
            person("passive_partnership_s_corp_income", year), 0
        )
        beyond_box_14 = max_(profit_share - max_(box_14, 0), 0)
        earnings = earnings + where(partner & (business_hours < 0), beyond_box_14, 0)
        weeks = min_(person("weeks_worked", year), WEEKS_IN_YEAR)
        weeks = where(job & business, 0, weeks)
        annual_hours = weekly_hours * weeks
        annual_work = meets_wage_floor(earnings, annual_hours, minimum_wage)
        works = verified_work | annual_work

        studies = in_eligible_education(person, year) & (
            education_weeks_remaining(person, period) != 0
        )
        other = person("co_ccap_other_activity", period)
        allowed_treatment = p.states.co.ccap.activity.substance_use_treatment
        other_activity = (other != other.possible_values.NONE) & (
            (other != other.possible_values.SUBSTANCE_USE_TREATMENT) | allowed_treatment
        )
        present = ~person("is_incarcerated", period)
        active = present & (works | studies | other_activity)
        # Being incapable of self-care stands in for a medical statement that
        # nobody entered. So does a disability, unless this person has an
        # entry for the month. An entered no stays a no.
        stated = reported(person, "co_ccap_incapacitated", period)
        incapacitated = (
            person("co_ccap_incapacitated", period)
            | person("is_incapable_of_self_care", year)
            | (person("is_disabled", year) & ~stated)
        )
        blocking = present & ~active & ~incapacitated

        age_limit = parameters(
            co_ccap_parameter_instant(period)
        ).gov.states.co.ccap.age_limit
        caretakers_active = child_caretakers_meet_activity(
            person, period, active, blocking, age_limit
        )
        child_welfare = person("co_ccap_child_welfare_activity_waiver", period)
        stabilization = person.spm_unit("co_ccap_homelessness_stabilization", period)
        return caretakers_active | child_welfare | stabilization


def education_weeks_remaining(person, period):
    # An input array contains -1 for everyone who did not report that month.
    # Carry each student's last nonnegative balance independently.
    name = "co_ccap_education_weeks_remaining"
    holder = person.get_holder(name)
    branch = person.simulation.branch_name
    balance = person.filled_array(-1)
    for month in sorted(holder.get_input_periods(branch), key=lambda m: m.start):
        if month.start > period.start:
            break
        reported = person(name, month)
        balance = where(reported >= 0, reported, balance)
    return balance


def child_caretakers_meet_activity(person, period, active, blocking, child_age_limit):
    # Attribute activity to the child even across SPM units.
    year = period.this_year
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
    age = each_age_in_month(person, period)
    # Without tax units Core puts every household on one return. Its two
    # inferred filers can both live elsewhere. Infer the adults separately
    # in each home in that case, respecting any supplied tax roles.
    shared_return = person.tax_unit.min(home) != person.tax_unit.max(home)
    supplied = person.tax_unit("tax_unit_roles_supplied", year)
    filer = where(shared_return & ~supplied, age >= 18, filer)
    has_filer = np.zeros(person.count, dtype=bool)
    filer_active = np.zeros_like(has_filer)
    filer_blocking = np.zeros_like(has_filer)
    other_blocker = np.zeros_like(has_filer)
    own = person("own_children_in_household", year)
    rest = own - linked_child_count(person, year)
    all_named = (own > 0) & (rest == 0)
    teen_count = np.zeros(person.count, dtype=int)
    teen_active = np.zeros_like(has_filer)
    for member in group_member_indices(person.tax_unit):
        co_resident = (member >= 0) & (member != row) & (home[member] == home)
        claims = co_resident & filer[member]
        teen = (
            co_resident
            & (age[member] >= child_age_limit)
            & (age[member] < 18)
            & (age[member] > age)
        )
        has_filer |= claims
        filer_active |= claims & active[member]
        filer_blocking |= claims & blocking[member]
        other_blocker |= claims & blocking[member] & ~all_named[member]
        teen_count += teen
        teen_active |= teen & active[member]

    unlinked = where(
        has_filer, filer_active & ~filer_blocking, (teen_count == 1) & teen_active
    )
    # A child-only record contains no evidence about the caretaker. Keep
    # the existing child tests in that case. A reported but inactive or
    # incarcerated adult is different: the activity test applies.
    unlinked |= person.household.nb_persons() == 1
    # When the child names one parent at home, that parent's spouse in the same
    # home is the second caretaker, whatever return either one files. The
    # model may also pair two adults solely from their ages. That inference
    # doesn't establish a marriage.
    parent = where(first >= 0, first, second)
    sole_parent = (first >= 0) ^ (second >= 0)
    marital_unit = person.marital_unit.members_entity_id
    inferred = person.marital_unit("is_couple_inferred_from_ages", year)
    # An own-child count shows a parent if it covers everyone in the home who
    # could be that person's child. It can only add a caretaker's activity. It
    # never asks anyone for one who isn't asked without it.
    possible = np.zeros(person.count, dtype=int)
    for member in group_member_indices(person.household):
        possible += (
            (member >= 0)
            & (age >= age[member] + PARENT_AGE_GAP)
            & (first[member] != row)
            & (second[member] != row)
        )
    counted = (rest > 0) & (rest >= possible)
    # Others on the child's return then don't matter, unless they report a
    # child of their own or an entry makes them the counted parent's spouse.
    counted_spouse = person.marital_unit.any(counted) & ~inferred
    # Under 3.111(D)(1)(c), a spouse cannot supply activity through a
    # counted parent who can provide care. Keep the parent's own activity
    # and any activity established independently by a parent ID.
    blocked_spouse = person.marital_unit.any(counted & blocking) & ~counted
    asked = (rest > 0) | counted_spouse
    open_slot = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    tax_unit = person.tax_unit.members_entity_id
    counted_active = np.zeros_like(has_filer)
    held = np.zeros_like(has_filer)
    # A counted parent filing apart can also supply activity when the
    # inactive claimant's entire count identifies other children.
    excused_return = has_filer & ~filer_active & ~other_blocker
    for member in group_member_indices(person.household):
        spouse = (
            sole_parent
            & (member >= 0)
            & (member != row)
            & (member != parent)
            & ~inferred[member]
            & (marital_unit[member] == marital_unit[parent])
        )
        linked_active |= spouse & active[member]
        linked_blocking |= spouse & blocking[member]
        reports = open_slot & (member >= 0) & (counted | counted_spouse)[member]
        reports &= active[member] & (age[member] >= age + PARENT_AGE_GAP)
        linked_active |= reports & ~blocked_spouse[member]
        same_return = tax_unit[member] == tax_unit
        counted_active |= reports & (same_return | excused_return)
        held |= (member >= 0) & asked[member] & blocking[member]
    unlinked |= counted_active & ~held
    return where(linked, linked_active & ~linked_blocking, unlinked)
