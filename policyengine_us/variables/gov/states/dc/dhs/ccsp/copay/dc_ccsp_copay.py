from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.ccsp.dc_ccsp_countable_income import (
    adjusted_standards,
    current_family_rules,
    family_members,
    fee_ratio,
)
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.dc_ccsp_eligible import (
    payment_children,
)
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.qualified_activity_or_need.dc_ccsp_caregiver import (
    caregiver_matches,
    child_rule,
    children_in_care,
    shared_only_child,
    sibling_caregivers,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


def _job_search_waiver(spm_unit, period, parameters):
    person = spm_unit.members
    waived = spm_unit.any(person("dc_ccsp_unemployment_job_search_eligible", period))
    # Manual §5.3 prohibits increases until redetermination. Each continuing
    # month links to the previous month, including the initial determination.
    continuing = ~waived
    while continuing.any():
        continuing = continuing & spm_unit.any(
            person("dc_ccsp_child_in_approved_period", period)
        )
        if not continuing.any():
            break
        period = period.offset(-1)
        eligibility = parameters(period).gov.states.dc.dhs.ccsp.eligibility
        if not eligibility.unemployment_compensation_qualifies:
            break
        prior_search = spm_unit.any(
            person("dc_ccsp_unemployment_job_search_eligible", period)
        )
        if (continuing & prior_search).any():
            waived = waived | (
                continuing & prior_search & spm_unit("dc_ccsp_eligible", period)
            )
            continuing = continuing & ~waived
    return waived


def family_fees(spm_unit, period, parameters, fees):
    """Apply manual §§5.1–5.2 to each identified family in the unit."""
    person = spm_unit.members
    year = period.this_year
    caregiver = person("dc_ccsp_caregiver", period)
    child = person("is_child", year)
    dependent = person("is_tax_unit_dependent", period)
    head_start = child & person("is_enrolled_in_head_start", year)
    unit = person.spm_unit
    separate_returns = (
        (person.tax_unit.nb_persons() == 2)
        & (person.tax_unit.sum(child & dependent) == 1)
        & (person.marital_unit.nb_persons() == 1)
    )
    two_returns = (
        (unit.nb_persons() == 4)
        & (unit.sum(child) == 2)
        & (unit.sum(caregiver & ~child & separate_returns) == 2)
    )
    first = person("parent_1_id", year) != 0
    second = person("parent_2_id", year) != 0
    own_children = person("own_children_in_household", year)
    counted = own_children > 0
    # With one dependent on each return, siblings who each count one
    # child cannot be the two parents of the same children (§2.5.5).
    one_each = two_returns & (unit.sum(caregiver & (own_children == 1)) == 2)
    siblings = one_each & ~unit.any(child & (first | second))
    if siblings.any():
        siblings &= sibling_caregivers(person, period, caregiver)
    # A count of one does not identify a missing second parent. Without
    # adult links, keep the original schedule for these unresolved returns.
    unlinked_adults = two_returns & ~unit.any(~child & (first | second))
    one_link_each = (unit.sum(child & (first ^ second)) == 2) & (
        unit.sum(caregiver & (linked_child_count(person, period, child) == 1)) == 2
    )
    uncertain = unlinked_adults & (
        (one_each & ~unit.any(first | second))
        | (one_link_each & unit.any(counted) & ~unit.any(own_children > 1))
    )
    if head_start.any():
        # Two returns with one child each can describe sisters or the
        # parents of both children. Keep the combined schedule until a
        # relationship establishes which family receives the waiver.
        unclear = (
            two_returns
            & (unit.sum(head_start) == 1)
            & ~unit.any(first | second | counted)
        )
        head_start = head_start & ~unclear & ~uncertain
    reported = (
        head_start
        | ((child | caregiver) & person("is_experiencing_domestic_violence", year))
        | (caregiver & person("is_in_substance_use_treatment_program", period))
    )
    # A dependent caregiver and their children already belong to the
    # applicant's family under §2.5.5, even in a three-generation home.
    dependent_adult = dependent & ~child & ~caregiver
    separate = (person.spm_unit.sum(caregiver & ~dependent) > 1) | person.spm_unit.any(
        dependent_adult
    )
    if not (reported | separate).any():
        return fees
    # Keep the existing family when the relationships cannot be separated.
    members = family_members(spm_unit, period)
    result = where(person.spm_unit.any(reported & members), 0, fees)
    settled, _ = caregiver_matches(person, period, caregiver)
    # Neither parent should be assessed again without the other (§2.5.5).
    shared = shared_only_child(person, period, caregiver)
    # With settled relationships and one child in care, every caregiver is
    # that child's parent or that parent's spouse (§2.5.5).
    in_care = children_in_care(person, period)
    shared |= (
        settled
        & (unit.sum(in_care) == 1)
        & (unit.sum(caregiver & ~child) > 1)
        & unit.any(
            caregiver & ~child & (linked_child_count(person, period, in_care) == 0)
        )
    )
    # A caregiver counting both children connects the two named parents
    # even when each child leaves the other parent blank (§2.5.5).
    both = (
        (person.household.sum(child) == 2)
        & (unit.sum(child) == 2)
        & (unit.sum(caregiver) == 2)
        & unit.any(
            caregiver
            & ~child
            & (own_children == 2)
            & (linked_child_count(person, period, ~child) == 0)
        )
    )
    # An unlinked dependent student may be the other parent or a relative.
    # Keep the original family size until a link or count settles it.
    possible_parent = (
        (unit.nb_persons() == 3)
        & unit.any(child & (first ^ second))
        & unit.any(
            dependent_adult
            & person("is_full_time_student", year)
            & ~counted
            & ~first
            & ~second
        )
    )
    # One filer can claim both children without establishing whether the
    # other caregiver is also a parent of both (§2.5.5).
    one_filer = (
        (unit.nb_persons() == 4)
        & (unit.sum(child) == 2)
        & (unit.sum(caregiver & ~child) == 2)
        & unit.any(caregiver & (person.tax_unit.sum(child & dependent) == 2))
        & one_link_each
        & ~unit.any(counted | (~child & (first | second)))
    )
    incomplete = one_link_each & (both | (unlinked_adults & ~unit.any(counted)))
    incomplete |= one_filer & ~unit.any(reported)
    incomplete |= uncertain | possible_parent
    # A single entered total cannot be allocated to two families without
    # individual incomes. Keep the combined schedule in that case.
    if has_input_for_period(spm_unit.simulation, "dc_ccsp_countable_income", period):
        monthly = unit("dc_ccsp_countable_income", period)
        supplied = np.isfinite(monthly) & ((monthly != 0) | ~np.signbit(monthly))
        sources = parameters(
            period
        ).gov.states.dc.dhs.ccsp.income.countable_income.sources
        has_income = np.zeros(person.count, dtype=bool)
        for source in sources:
            has_income |= person(source, year) != 0
            if has_input_for_period(person.simulation, source, period):
                has_income |= person(source, period) != 0
        incomplete |= supplied & ~unit.any(has_income)
    # Use the unmarried partner flag for "domestic partner" (§2.5.5).
    incomplete |= (unit.sum(caregiver & ~child) == 2) & unit.any(
        caregiver & person("is_unmarried_partner_of_household_head", year)
    )
    remaining = caregiver & separate & (settled | siblings) & ~shared & ~incomplete
    if not remaining.any():
        return result

    paying = payment_children(person, period)
    age = person("age_in_month", period)
    days = person("childcare_attending_days_per_month", year)
    full_time = person("dc_ccsp_is_full_time", period)
    p = parameters(period).gov.states.dc.dhs.ccsp.copay
    while remaining.any():
        applicant = person.get_rank(person.spm_unit, age, remaining) == 0
        family = family_members(spm_unit, period, applicant)
        family = where(siblings, person.tax_unit.any(applicant), family)
        active = person.spm_unit.any(applicant)
        remaining &= ~family
        # Reuse the regular schedule when the applicant has the whole unit.
        smaller = active & person.spm_unit.any(members & ~family)
        if not smaller.any():
            continue
        ratio = fee_ratio(person, period, parameters, family)
        rank = person.get_rank(person.spm_unit, age, paying & family)
        amount = np.zeros(person.count)
        for index, scale in enumerate((p.first_child, p.second_child)):
            rate = where(
                full_time, scale.full_time.calc(ratio), scale.part_time.calc(ratio)
            )
            amount += where(rank == index, rate * days, 0)
        waived = person.spm_unit.any(reported & family)
        if (one_filer & smaller).any():
            # §2.5. The entry limit is a whole percentage, so the scale's
            # rounded-up percent exceeds it starting with the next cent.
            limit = parameters(period).gov.states.dc.dhs.ccsp.income.income_limit
            above = ratio > limit.new_applicants_rate
            exempt = child_rule(
                person,
                period,
                "dc_ccsp_income_test_waived",
                "dc_ccsp_child_income_test_waived",
            )
            excluded = above & ~unit("dc_ccsp_enrolled", period) & ~exempt
            amount = where(one_filer & excluded, 0, amount)
        result = where(smaller & family, where(waived, 0, amount), result)
    # §5.2. With a joint waiver, charge nothing if neither family would
    # pay separately. Otherwise retain the original joint schedule.
    result = where(one_filer & unit.any(result > 0), fees, result)
    return result


def scheduled_copay(spm_unit, period, parameters):
    p = parameters(period).gov.states.dc.dhs.ccsp.copay
    person = spm_unit.members
    waived = child_rule(
        person, period, "dc_ccsp_qualified_need_eligible", "dc_ccsp_child_need"
    )
    countable_income = spm_unit("dc_ccsp_countable_income", period)
    fpg = spm_unit("spm_unit_fpg", period)
    income_eligible = countable_income < fpg * p.exempted_rate
    standards = adjusted_standards(spm_unit, period, parameters)
    if standards is not None:
        changed, annual, guideline, _ = standards
        income_eligible = where(
            changed, annual < guideline * p.exempted_rate, income_eligible
        )
    job_search_exempt = _job_search_waiver(spm_unit, period, parameters)
    fees = person("dc_ccsp_first_child_copay", period) + person(
        "dc_ccsp_second_child_copay", period
    )
    fees = where(spm_unit.project(income_eligible), 0, fees)
    if current_family_rules(period):
        fees = family_fees(spm_unit, period, parameters, fees)
    total_copay = spm_unit.sum(where(waived, 0, fees))

    return where(job_search_exempt, 0, total_copay)


def lowest_copay_since_approval(spm_unit, period, parameters):
    """This month's fee, or a lower one from earlier in the same approval.

    Manual section 5.3 bars a higher fee until redetermination and allows a lower
    one. The months count back only while every child who takes part is within an
    approved period, the family qualified, and the care stayed the same.
    """
    copay = scheduled_copay(spm_unit, period, parameters)
    continuing = copay > 0
    if not current_family_rules(period) or not continuing.any():
        return copay
    person = spm_unit.members
    child = payment_children(person, period)
    days = person("childcare_attending_days_per_month", period.this_year)
    full_time = person("dc_ccsp_is_full_time", period)
    month = period
    while True:
        approved = person("dc_ccsp_child_in_approved_period", month)
        continuing = continuing & spm_unit.all(approved | ~child)
        month = month.offset(-1)
        if not continuing.any() or not current_family_rules(month):
            return copay
        same_care = (
            person("childcare_attending_days_per_month", month.this_year) == days
        ) & (person("dc_ccsp_is_full_time", month) == full_time)
        continuing = (
            continuing
            & spm_unit("dc_ccsp_eligible", month)
            & spm_unit.all(same_care | ~child)
        )
        earlier = scheduled_copay(spm_unit, month, parameters)
        copay = where(continuing, min_(copay, earlier), copay)


class dc_ccsp_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "DC Child Care Subsidy Program (CCSP) copay"
    definition_period = MONTH
    reference = (
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/Sliding%20Fee%20Scale.pdf",
        # PDF pages 28-29
        "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=28",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        return lowest_copay_since_approval(spm_unit, period, parameters)
