from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    itemizes_childcare_charges,
    reports_childcare_charge,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    possible_parent,
)
from policyengine_us.variables.household.expense.childcare.shares_childcare_bill import (
    older_child_shares_bill,
)


def assigned_paid_care(person, period, parameters):
    """Whether an explicit yes establishes paid care without a schedule."""
    year = period.this_year
    sharing = "shares_childcare_bill"
    entered = reported(person, sharing, year)
    if not entered.any():
        return entered
    free = reports_childcare_charge(person, year) & (
        person("pre_subsidy_childcare_expenses", year) == 0
    )
    assigned = entered & person(sharing, year) & ~free
    p = parameters(period).gov.states.tn.dhs.ccap.eligibility
    age = person("age", year)
    special = (age >= p.child_age_limit) & (age <= p.special_needs_age_limit)
    if not (assigned & special).any():
        return assigned
    return assigned & (~special | has_possible_caretaker(person, year))


def other_adults(person, year, group):
    """Yield each member's index, other-adult mask and spouse/partner mask."""
    # 45 CFR 98.20(a)(1), (3) and 98.2, TN State Plan 2.2.1(b)-(d).
    # Use the relationship evidence from older_child_shares_bill, comparing
    # each candidate to the child because both can be eighteen.
    unit = person.spm_unit
    marital = person.marital_unit
    marital_id = marital.reference_entity.members_entity_id
    # A guardian and youth can both be 18. Ages alone do not establish marriage.
    couple = (marital.nb_persons() == 2) & ~marital(
        "is_couple_inferred_from_ages", year
    )
    adult = person("age", year) >= 18
    reports_spouse = (
        adult
        & (marital.nb_persons() == 1)
        & person.tax_unit("cohabitating_spouses", year)
    )
    tax_id = person.tax_unit.reference_entity.members_entity_id
    filing_apart = reports_spouse & (unit.sum(reports_spouse) == 2)
    head = person("is_household_head", year)
    possible_head = head | ~person.household.any(head)
    unmarried = person("is_unmarried_partner_of_household_head", year)
    partner = person("is_household_spouse", year) | unmarried

    own = np.arange(person.count)
    for member in group_member_indices(group):
        other = (member >= 0) & (member != own)
        spouse = couple & (marital_id == marital_id[member])
        spouse |= filing_apart & reports_spouse[member] & (tax_id != tax_id[member])
        # An explicit partner of the head is not a caretaker, even when
        # the youth also has a spouse in a known marital unit.
        spouse |= (head & unmarried[member]) | (unmarried & head[member])
        # A household role cannot give a youth in a known couple another spouse.
        spouse |= ~couple & (
            (possible_head & partner[member]) | (partner & possible_head[member])
        )
        yield member, other & adult[member], spouse


def has_possible_caretaker(person, year):
    first, second = co_resident_parent_indices(person, year)
    found = (first >= 0) | (second >= 0)
    unknown_parent = ~has_parent_ids(person, year)
    free_slot = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    age = person("age", year)
    parent = possible_parent(person, year) & (
        person("own_children_in_household", year) > 0
    )
    capable = ~person("is_incapable_of_self_care", year)
    for member, other, spouse in other_adults(person, year, person.spm_unit):
        # An absent parent's ID can leave room for a parent who reports the child.
        inferred = free_slot & parent[member] & (age[member] >= age + PARENT_AGE_GAP)
        found |= other & ~spouse & (capable[member] | unknown_parent | inferred)
    return found


def lives_without_caretaker(person, period, parameters):
    """Exclude spouse-only homes and lone adults even with scheduled care."""
    year = period.this_year
    p = parameters(period).gov.states.tn.dhs.ccap.eligibility
    age = person("age", year)
    youth = (age >= p.child_age_limit) & (age <= p.special_needs_age_limit)
    if not youth.any():
        return youth
    first, second = co_resident_parent_indices(person, year)
    no_parent = (first < 0) & (second < 0)
    # Use the same evidence as for assigned care. An adult who needs
    # care cannot stand in for a caretaker when both parents are absent.
    unknown_parent = ~has_parent_ids(person, year)
    free_slot = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    parent = possible_parent(person, year) & (
        person("own_children_in_household", year) > 0
    )
    capable = ~person("is_incapable_of_self_care", year)
    # A minor entered alone may have a parent missing from the input.
    has_spouse = np.zeros(person.count, dtype=bool)
    for member, other, spouse in other_adults(person, year, person.household):
        has_spouse |= other & spouse
        inferred = free_slot & parent[member] & (age[member] >= age + PARENT_AGE_GAP)
        no_parent &= ~(other & ~spouse & (capable[member] | unknown_parent | inferred))
    return youth & no_parent & (has_spouse | (age == 18))


class tn_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Tennessee CCAP benefit amount"
    definition_period = MONTH
    defined_for = "tn_ccap_eligible"
    documentation = (
        "Each child's pre_subsidy_childcare_expenses takes priority. For a "
        "shared bill, shares_childcare_bill answers decide who takes a share. "
        "Children without an answer share equally if they have hours or days "
        "of care. A yes also means care, at the full-time rate if hours are "
        "blank. Without a yes, blank hours and days mean no care. Do not "
        "enter a yes for a child staying home. At ages 13 through 18, a yes "
        "without hours or days requires a linked parent in the household "
        "or a possible parent or caretaker in the same SPM unit. Even with "
        "a schedule, a spouse or partner alone cannot qualify as caretaker, "
        "and a lone 18-year-old cannot qualify for care. A minor entered "
        "alone can still qualify with a schedule. "
        "A $0 charge or a no "
        "marks free care. If the answers leave nobody, use the care schedules "
        "again, still excluding children with a $0 charge. Enter each child's "
        "own pre_subsidy_childcare_expenses when prices differ or a child in "
        "care is too old for the program."
    )
    reference = (
        "https://www.ecfr.gov/current/title-45/section-98.20",
        "https://www.ecfr.gov/current/title-45/section-98.2",
        # PDF pages 23-24
        "https://www.tn.gov/content/dam/tn/human-services/documents/CCDF%20State%20Plan%20FFY%202025-2027%20Tennessee.pdf#page=23",
        "https://publications.tnsosfiles.com/rules/1240/1240-01/1240-01-54.20170308.pdf#page=1",
        "https://www.tn.gov/content/dam/tn/human-services/documents/Reimbursement_Rate_Chart_1.1.26.pdf",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.tn.dhs.ccap
        if not p.in_effect:
            return 0

        copay = spm_unit("tn_ccap_copay", period)
        # The rate chart sets a separate weekly rate for each child, from that
        # child's age category, provider type, county tier, and QRIS tier, so
        # the lesser-of comparison applies per child before summing. Pooling
        # the caps first would let one child's unused rate headroom cover
        # another child's above-rate charges.
        person = spm_unit.members
        max_weekly_benefit = person("tn_ccap_max_weekly_benefit", period)
        max_monthly_benefit = max_weekly_benefit * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)
        year = period.this_year
        # Children can qualify through age 18 under the special eligibility rules.
        is_child = person("is_child", year) | person("tn_ccap_eligible_child", period)
        in_care = is_child & (
            (person("childcare_hours_per_week", year) > 0)
            | (person("childcare_hours_per_day", year) > 0)
            | (person("childcare_attending_days_per_month", year) > 0)
            | (person("childcare_days_per_week", year) > 0)
        )

        # 45 CFR 98.20(a)(3) requires a parent or caretaker at home.
        # A spouse alone does not qualify. Explicit assignments below stand.
        at_eighteen = in_care & (person("age", year) == 18)
        if at_eighteen.any():
            in_care = in_care & (
                ~at_eighteen | older_child_shares_bill(person, year, parameters)
            )

        # Itemized provider charges take precedence over a family total.
        # A reported zero means free care and takes no share of a pooled bill.
        itemized = itemizes_childcare_charges(spm_unit, year)
        unpriced = ~reports_childcare_charge(person, year)
        shares_bill = in_care & unpriced
        sharing = "shares_childcare_bill"
        entered = reported(person, sharing, year)
        if entered.any():
            # Core fills omitted answers with False. Keep each person's
            # schedule unless they answered, and fall back by family if
            # the answers leave nobody to pay for.
            assigned = where(entered, person(sharing, year), in_care) & unpriced
            shares_bill = where(
                spm_unit.project(spm_unit.any(assigned)), assigned, shares_bill
            )
        count = spm_unit.sum(shares_bill)
        bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        # Split the original bill directly so eligible 18-year-olds share
        # equally with minors. Without a schedule, keep the usual charges.
        split_bill = (bill > 0) & ~itemized & (count > 0)
        per_child = bill / max_(count, 1)
        child_expenses = (
            where(
                spm_unit.project(split_bill),
                spm_unit.project(per_child) * shares_bill,
                person("pre_subsidy_childcare_expenses", year),
            )
            / MONTHS_IN_YEAR
        )

        # Reimbursement is the lesser of the provider charge and the state rate,
        # less the parent copay.
        capped_expenses = spm_unit.sum(min_(child_expenses, max_monthly_benefit))
        return max_(capped_expenses - copay, 0)
