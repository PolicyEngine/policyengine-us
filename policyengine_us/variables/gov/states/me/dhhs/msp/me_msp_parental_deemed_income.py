from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
)


def _parent_rows(person, period):
    year = period.this_year
    first, second = co_resident_parent_indices(person, year)
    # When parent links are missing, use the co-resident tax head and spouse
    # of a related dependent. A named absent parent never triggers inference.
    infer = (
        ~has_parent_ids(person, year)
        & person("is_tax_unit_dependent", year)
        & person("is_related_to_head_or_spouse", year)
    )
    rows = np.arange(person.count)
    home = person.household.reference_entity.members_entity_id

    step_id = person("me_msp_stepparent_id", period)
    person_id = person("person_id", year)

    def parent(link, role):
        candidate = (
            person.tax_unit.sum(where(person(role, year), rows + 1, 0)).astype(int) - 1
        )
        resident = (candidate >= 0) & (home[np.maximum(candidate, 0)] == home)
        parent_row = where(infer & resident & (candidate != rows), candidate, link)
        is_step = (step_id >= 0) & (person_id[np.maximum(parent_row, 0)] == step_id)
        return where(is_step, -1, parent_row)

    return parent(first, "is_tax_unit_head"), parent(second, "is_tax_unit_spouse")


class me_msp_parental_deemed_income(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.ME
    label = "Maine Medicare Savings Program income deemed from parents"
    documentation = (
        "Monthly income deemed to a child from co-resident legal parents. "
        "Set me_msp_stepparent_id when a named or presumed parent is a "
        "stepparent. A linked parent’s unnamed spouse is already excluded."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/maine/10-144-C-M-R-ch-332-SS-8-3",
        "https://www.law.cornell.edu/regulations/maine/10-144-C-M-R-ch-332-SS-7-2",
        "https://www.law.cornell.edu/regulations/maine/10-144-C-M-R-ch-332-SS-7-3",
        "https://www.maine.gov/sos/sites/maine.gov.sos/files/content/assets/144c332-appendices-charts.pdf#page=28",
    )

    def formula(person, period, parameters):
        year = period.this_year
        msp = parameters(period).gov.states.me.dhhs.msp
        age_limit = msp.parental_deeming_age_limit
        age = person("monthly_age", period)
        # Deeming continues through the month the child turns 18.
        child = (age < age_limit) | (
            (age == age_limit) & (person("monthly_age", period.last_month) < age_limit)
        )
        on_medicare = person("is_medicare_eligible", year)
        if not np.any(child & on_medicare):
            return 0

        first, second = _parent_rows(person, period)
        receives_ssi = person("receives_ssi", period)
        receives_ssp = person("me_ssp", period) > 0
        # Part 7 §3.4 includes otherwise eligible blind or disabled siblings
        # in the pool even when they receive neither cash benefits nor Medicare.
        categorically_eligible = person("is_ssi_aged_blind_disabled", year) & person(
            "is_medicaid_immigration_status_eligible", year
        )
        recipient = child & (
            on_medicare | categorically_eligible | receives_ssi | receives_ssp
        )
        earned = max_(person("ssi_earned_income", period), 0)
        unearned = max_(person("ssi_unearned_income", period), 0)
        # Section 2.2.2(II) excludes cash-maintenance payments and the income
        # counted or excluded in their budget, and gives no parent allocation.
        family_on_tanf = person.spm_unit("is_tanf_enrolled", period)
        parent_on_cash_assistance = (
            receives_ssi
            | receives_ssp
            | (person("medicaid_ltss_needs_based_income", period) > 0)
            | (family_on_tanf & person("ssi_receives_public_income_maintenance", year))
        )
        support = person("child_support_expense", period)
        parent_earned = where(
            parent_on_cash_assistance, 0, max_(earned - max_(support - unearned, 0), 0)
        )
        parent_unearned = where(
            parent_on_cash_assistance, 0, max_(unearned - support, 0)
        )

        def from_parents(values):
            return sum(
                where(row >= 0, values[np.maximum(row, 0)], 0)
                for row in (first, second)
            )

        ssi = parameters(period).gov.ssa.ssi
        parent_count = from_parents(~parent_on_cash_assistance)
        living_allowance = where(
            parent_count > 1, ssi.amount.couple, parent_count * ssi.amount.individual
        )
        own_allocation = max_(
            ssi.amount.individual * msp.allocation_rate - earned - unearned, 0
        )
        regular = person("medicaid_ltss_is_ssi_regularly_attending_student", period)
        reported = person(
            "medicaid_ltss_is_ssi_regularly_attending_student_explicit_marker", period
        )
        attending = regular | (person("is_full_time_student", year) & ~reported)
        allocation_age = (age < age_limit) | (
            attending & (age < ssi.eligibility.child.deeming_student_age_limit)
        )
        ineligible_child = allocation_age & ~recipient & ~family_on_tanf
        # Part 7 §3.4 redistributes a sibling's excess above the individual
        # Categorically Needy standard. The $20 and $55 are applied to each
        # child's own budget after deeming, not to the parents' living allowance.
        guideline = fpg(1, "CONTIGUOUS_US", period, parameters) / MONTHS_IN_YEAR
        counted_earnings = _apply_ssi_exclusions_monthly(
            earned,
            0,
            parameters,
            period,
            general_exclusion=0,
            impairment_work_expense=person(
                "medicaid_ltss_impairment_related_work_expenses", period
            ),
            blind_work_expense=person("medicaid_ltss_blind_work_expenses", period),
        )
        capacity = max_(
            guideline
            + ssi.income.exclusions.general
            + msp.income_disregard.individual
            - unearned
            - counted_earnings,
            0,
        )

        child_allocations = np.zeros(person.count)
        recipients = np.zeros(person.count, dtype=int)
        capacities = []
        for member in household_member_indices(person):
            i = np.maximum(member, 0)
            shared_parent = (
                (first >= 0) & ((first == first[i]) | (first == second[i]))
            ) | ((second >= 0) & ((second == first[i]) | (second == second[i])))
            sibling = (member >= 0) & shared_parent
            child_allocations = child_allocations + where(
                sibling & ineligible_child[i], own_allocation[i], 0
            )
            shares = sibling & recipient[i]
            recipients = recipients + shares
            capacities.append(where(shares, capacity[i], np.inf))

        parental_income = _apply_ssi_exclusions_monthly(
            from_parents(parent_earned),
            from_parents(parent_unearned),
            parameters,
            period,
            general_exclusion=ssi.income.exclusions.general + child_allocations,
        )
        pool = max_(parental_income - living_allowance, 0)
        share = pool / max_(recipients, 1)
        if np.any(recipients > 1):
            # Fill the lowest-capacity children's shares first and split the
            # remainder among their siblings. Keep all income in the household
            # budget even when the pool exceeds every child's available room.
            caps = np.sort(capacities, axis=0)
            available = np.sum(where(np.isfinite(caps), caps, 0), axis=0)
            excess = max_(pool - available, 0)
            remaining = pool - excess
            count = recipients.copy()
            for cap in caps:
                level = remaining / max_(count, 1)
                filled = (count > 1) & (cap < level)
                remaining = remaining - where(filled, cap, 0)
                count = count - filled
            share = min_(capacity, remaining / max_(count, 1)) + excess / max_(
                recipients, 1
            )
        return where(recipient & (recipients > 0), share, 0)
