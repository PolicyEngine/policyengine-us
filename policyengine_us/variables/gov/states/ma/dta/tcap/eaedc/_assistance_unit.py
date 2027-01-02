"""Shared steps for choosing the people in a Massachusetts EAEDC assistance unit.

A spouse, a caretaker and a carer each live in the same SPM unit as the
person they are matched with. No step depends on the order of the people:
an ID only separates people whose amounts are equal.
"""

from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
)


def spouse_in_unit(person, period):
    """The row of each person's spouse in the same SPM unit, or -1."""
    spouse = _ssi_spouse_index(person, period.this_year)
    unit_id = person.spm_unit.reference_entity.members_entity_id
    return where(unit_id[max_(spouse, 0)] == unit_id, spouse, -1)


def meets_status_rule(person, period):
    """Whether immigration status leaves a person able to join a unit.

    106 CMR 703.700(C)(b) leaves out a person who "does not meet the EAEDC
    citizenship and alienage requirements".
    """
    status = person("immigration_status", period.this_year)
    return status != status.possible_values.UNDOCUMENTED


def receives_ssi_or_supplement(person, period):
    """Whether a person gets SSI or the State Supplement this month.

    106 CMR 704.250 says that "All income of any member of the household" who
    receives either one is "never countable".
    """
    return (
        (person("ssi", period) > 0)
        | person("receives_ssi", period)
        | (person("ma_state_supplement", period) > 0)
    )


def meets_custody_rule(person, period):
    """Apply 106 CMR 703.700(A)(3) separately to each ward each month."""
    status = person("ma_eaedc_caretaker_custody_status", period)
    values = status.possible_values
    verified = person("ma_eaedc_caretaker_custody_eligible", period)
    return where(
        status == values.UNSPECIFIED,
        verified,
        (status == values.PENDING) | (status == values.GOOD_CAUSE),
    )


def children_in_home(person, period):
    """Wards, wards with their siblings, and TAFDC dependent children.

    A ward is an unrelated dependent child. A sibling or half-sibling shares a
    reported parent with a ward. A TAFDC dependent child passes that program's
    age, relationship and tax dependent tests. Income is not tested.
    """
    ward = person("ma_eaedc_eligible_dependent", period)
    first = person("parent_1_id", period.this_year)
    second = person("parent_2_id", period.this_year)
    sibling = np.zeros(person.count, dtype=bool)
    if np.any(ward & ((first != 0) | (second != 0))):
        for row in group_member_indices(person.spm_unit):
            for parent in (first, second):
                sibling |= (
                    (row >= 0)
                    & ward[row]
                    & (parent[row] != 0)
                    & ((first == parent[row]) | (second == parent[row]))
                )
    # An explicit EAEDC dependent input identifies an unrelated child
    # even when the relationship input is left at its default.
    tafdc_child = ~ward & person("ma_tafdc_eligible_dependent", period.this_year)
    return ward, ward | sibling, tafdc_child


def heads_and_spouses_with(person, period, dependents):
    """Heads and spouses of the tax unit of one of ``dependents``."""
    head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
    # People with the same number share both a tax unit and an SPM unit.
    unit = person.spm_unit.reference_entity
    tax_unit_id = person.tax_unit.reference_entity.members_entity_id
    home = tax_unit_id.astype(np.int64) * unit.count + unit.members_entity_id
    return head_or_spouse & np.isin(home, home[dependents])


def parents_named_by(person, period, children):
    """People in the same SPM unit whom one of ``children`` names as a parent."""
    unit_id = person.spm_unit.reference_entity.members_entity_id
    named = np.zeros(person.count, dtype=bool)
    for parent in co_resident_parent_indices(person, period):
        same_unit = (parent >= 0) & (unit_id[max_(parent, 0)] == unit_id)
        named[parent[children & same_unit]] = True
    return named


def adults_who_care_for(person, period, parameters, cared_for):
    """Adult heads and spouses of the tax unit of someone they care for."""
    p = parameters(period).gov.states.ma.dta.tcap.eaedc.age_threshold
    adult = person("age_in_month", period) >= p.caretaker
    return adult & heads_and_spouses_with(person, period, cared_for)


def reports_unlinked_child(person, period, unlinked_child):
    """Adults whose own-child count covers a child who names no parent.

    Unmarried parents can file separately. The count must cover everybody at
    home at least 12 years younger who could be this adult's child.
    """
    age = person("age_in_month", period)
    own = person("own_children_in_household", period.this_year)
    possible = np.zeros(person.count, dtype=int)
    first = person("parent_1_id", period.this_year)
    second = person("parent_2_id", period.this_year)
    ids = person("person_id", period.this_year)
    for member in group_member_indices(person.household):
        open_slot = (first[member] == 0) | (second[member] == 0)
        named = (first[member] == ids) | (second[member] == ids)
        possible += (
            (member >= 0) & (age - age[member] >= PARENT_AGE_GAP) & (open_slot | named)
        )
    youngest = person.spm_unit.min(where(unlinked_child, age, np.inf))
    return (own > 0) & (own >= possible) & (age - youngest >= PARENT_AGE_GAP)


def possible_second_parent(person, period, children):
    """Return possible second parents and those confirmed by their counts."""
    year = period.this_year
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    partial = children & ((first == 0) | (second == 0))
    result = np.zeros(person.count, dtype=bool)
    # The EAEDC standards supporting separate claims start in January 2022.
    if period.start < (2022, 1, 1) or not np.any(partial):
        return result, result

    one, two = co_resident_parent_indices(person, period)
    named = max_(one, two)
    own = person("own_children_in_household", year)
    missing = ~reported(person, "own_children_in_household", year)
    claimed = person("is_tax_unit_dependent", year)
    age = person("age_in_month", period)
    tax = person.tax_unit.reference_entity.members_entity_id
    units = person.spm_unit.reference_entity.members_entity_id
    rows = np.arange(person.count)
    # Only the second adult needs to report a count. When the named parent
    # could also be their child, retain the claimed adult in the family
    # until a link resolves the ambiguity.
    covers_all = reports_unlinked_child(person, period, partial)
    for child in group_member_indices(person.household):
        parent = named[child]
        grandparent = (parent >= 0) & ((one[parent] == rows) | (two[parent] == rows))
        possible = age - age[child] >= PARENT_AGE_GAP
        # With no resident link a positive count may refer to the filer.
        # Retain the claimed adult on the child's return until resolved.
        ambiguous = (
            (own > 0)
            & possible
            & ((parent < 0) | (age - age[parent] >= PARENT_AGE_GAP))
        )
        fallback = (
            claimed
            & (tax == tax[child])
            & ((missing & (possible | (parent >= 0))) | ambiguous)
        )
        result |= (
            (child >= 0)
            & partial[child]
            & (units == units[child])
            & (rows != child)
            & ~grandparent
            & (fallback | ((parent >= 0) & possible & covers_all))
        )
    return result, result & covers_all


def tafdc_comes_first(person, period):
    """Whether a person is a parent whose family can get TAFDC.

    Chapter 117A, section 3 says that a person "shall not be eligible for
    assistance under the provisions of this chapter if said person is eligible
    to receive assistance under" chapter 118, which is TAFDC. Reporting
    an application does not override a confirmed parent's eligibility.

    106 CMR 704.305(A)(1)(b) puts "the parent of the dependent child living in
    the same household as the dependent child" in the TAFDC unit, whoever
    claims the child. A single link can leave a second parent unnamed.
    For children with no links, use the tax head and spouse and their spouses.
    Unmarried parents who file separately count if each reports the child
    in own_children_in_household.
    """
    _, _, tafdc_child = children_in_home(person, period)
    unlinked_child = tafdc_child & ~has_parent_ids(person, period.this_year)
    head_or_spouse = heads_and_spouses_with(person, period, unlinked_child)
    spouse = spouse_in_unit(person, period)
    confirmed = parents_named_by(person, period, tafdc_child)
    counted = reports_unlinked_child(person, period, unlinked_child)
    possible, resolved = possible_second_parent(person, period, tafdc_child)
    parent = (
        head_or_spouse
        | ((spouse >= 0) & head_or_spouse[max_(spouse, 0)])
        | confirmed
        | counted
        | possible
    )
    # 704.260 includes equality even if only September's allowance is
    # payable. Preserve the existing payment test outside two-parent homes.
    tafdc = person.spm_unit("ma_tafdc_if_claimed", period).astype(np.float64)
    priority = np.rint(tafdc * 100) > 0
    if period.start >= (2022, 1, 1):
        priority = where(
            person.spm_unit.sum(parent) > 1,
            person.spm_unit("ma_tafdc_eligible", period),
            priority,
        )
    report = person("ma_eaedc_reported_assistance_unit_membership", period)
    included = report == report.possible_values.INCLUDED
    # When a teen parent has their own TAFDC unit, the teen parent's parents
    # are not in it (106 CMR 704.236), so they cannot get TAFDC there.
    left_out = person("ma_tafdc_excluded_from_teen_parent_unit", period)
    if period.start >= (2022, 1, 1):
        included &= ~(confirmed | counted | resolved)
    return parent & priority & ~included & ~left_out


def one_person_applicants(person, period):
    """People who can each apply for a unit of one.

    106 CMR 704.310(A)(1), (2) and (4) make a unit of each elderly person,
    disabled person and "person caring for a disabled person". A carer is left
    to the joint calculation when a report gives the size of the unit or
    names two or more of its members.
    """
    unit = person.spm_unit
    report = person("ma_eaedc_reported_assistance_unit_membership", period)
    included = report == report.possible_values.INCLUDED
    reported_size = unit("ma_eaedc_reported_assistance_unit_size", period)
    unit_reported = (reported_size > 0) | (unit.sum(included) > 1)
    carer = person("ma_eaedc_carer_applicant", period)
    return person("ma_eaedc_elderly_or_disabled_applicant", period) | (
        carer & ~unit_reported
    )


def earned_income_parts(person, period, parameters):
    """Each person's countable earnings, the part that dependent care can
    reduce, and their dependent care deduction."""
    earnings = person("ma_eaedc_earned_income_after_disregard_person", period)
    # Per 106 CMR 704.275(B)(3), the dependent care deduction is not
    # applied to income from a renter, roomer, or boarder. It reduces only
    # each member's other earned income after the work-related expense
    # deduction and the disregards. The work-related expense deduction and
    # the flat disregard come off the other earned income first, so the
    # part of the member's income after disregard that comes from roomers
    # and boarders is that income after the percentage disregard (applied
    # in the same months as in ma_eaedc_earned_income_after_disregard_person),
    # up to the member's total.
    p = parameters(period).gov.states.ma.dta.tcap.eaedc.deductions.income_disregard
    roomer_and_boarder_income = person("ma_tcap_roomer_and_boarder_income", period)
    if period.start.month <= p.percentage.months:
        roomer_and_boarder_income = roomer_and_boarder_income * (1 - p.percentage.rate)
    deductible_earnings = earnings - min_(earnings, roomer_and_boarder_income)
    care = person("ma_eaedc_dependent_care_deduction_person", period)
    return earnings, deductible_earnings, care


def counted_people(person, period):
    """People whose income and standard count: the separate applicants, or
    else the members of one unit."""
    separate = person("ma_eaedc_separate_applicant", period)
    member = person("ma_eaedc_assistance_unit_member", period)
    return where(person.spm_unit.any(separate), separate, member)


def countable_support_receipts(person, period):
    """Remove support held for SSI recipients before sharing exclusions."""
    year = period.this_year
    receipts = person("child_support_received", year).astype(np.float64)
    if not np.any(receipts > 0):
        return receipts / 12
    on_ssi = receives_ssi_or_supplement(person, period)
    if not np.any(on_ssi):
        return receipts / 12
    held = person("child_support_for_beneficiary", year).astype(np.float64)
    receipt_cents = np.rint(receipts * 100)
    held_cents = np.rint(held * 100)

    # 106 CMR 704.250(A) excludes the beneficiary's income even if a
    # co-resident collects it. Without an ID require a single possible payee.
    beneficiary = (held_cents > 0) & on_ssi
    holder = person("child_support_holder_id", year)
    ids = person("person_id", year)
    rows = np.arange(person.count)
    payee = np.full(person.count, -1)
    matches = np.zeros(person.count, dtype=int)
    for member in group_member_indices(person.household):
        match = (
            beneficiary
            & (member >= 0)
            & (member != rows)
            & (receipt_cents[member] >= held_cents)
            & ((holder == 0) | (holder == ids[member]))
        )
        matches += match
        payee[match] = member[match]
    unique = matches == 1
    excluded = np.bincount(payee[unique], weights=held[unique], minlength=person.count)
    # A blank amount leaves ownership open, unlike an explicit zero.
    # Retain the prior exclusion only in the affected household.
    missing = on_ssi & ~reported(person, "child_support_for_beneficiary", year)
    unresolved = person.household.any(missing | (matches > 1))
    return where(unresolved, 0, max_(receipts - excluded, 0) / 12)


def eaedc_unearned_income(person, period, parameters, *, in_unit, total=None):
    """106 CMR 704.210(B) and 704.240(A)(3)(a), for EAEDC only."""
    other = person("ma_tcap_gross_unearned_income", period)
    # Retain TCAP income before the January 2022 EAEDC standards.
    if period.start < (2022, 1, 1):
        return other if total is None else total(other)
    support = countable_support_receipts(person, period)
    if not in_unit:
        return other + person("workers_compensation", period) + support
    # 704.250(GG): apply each child's exclusion to their own support first.
    # Only support reported by adults can use the remaining exclusions.
    p = parameters(period).gov.states.ma.dta.tcap
    children = person("age_in_month", period) < p.eaedc.age_threshold.dependent
    exclusion = children * p.deductions.child_support_received
    if total is None:
        return other + max_(support - exclusion, 0)
    child_support = where(children, support, 0)
    excess = total(max_(child_support - exclusion, 0))
    remaining = total(max_(exclusion - child_support, 0))
    pooled = total(where(children, 0, support))
    return total(other) + excess + max_(pooled - remaining, 0)


def unearned_and_deemed_income(spm_unit, period, parameters, counted, separate=None):
    """Count the unit's unearned income and income deemed by outside spouses."""
    person = spm_unit.members

    def total(amount):
        return spm_unit.sum(where(counted, amount, 0))

    spouse = spouse_in_unit(person, period)
    spouse_applies = (spouse >= 0) & counted[max_(spouse, 0)]
    unearned = eaedc_unearned_income(
        person, period, parameters, in_unit=True, total=total
    )
    if separate is not None and np.any(separate):
        # Separate applicants in the same home cannot share exclusions.
        alone = eaedc_unearned_income(person, period, parameters, in_unit=True)
        unearned = where(spm_unit.any(separate), total(alone), unearned)
    deemed = person("ma_eaedc_deemed_spouse_income", period)
    return unearned + total(where(spouse_applies, 0, deemed))


def countable_income_with(person, period, parameters, others):
    """Own countable income of a unit made up of each person and ``others``."""
    unit = person.spm_unit

    def total(amount):
        return amount + unit.sum(where(others, amount, 0))

    earnings, deductible_earnings, care = earned_income_parts(
        person, period, parameters
    )
    earned = total(earnings) - min_(total(care), total(deductible_earnings))
    return earned + eaedc_unearned_income(
        person, period, parameters, in_unit=True, total=total
    )


def income_if_alone(person, period, parameters):
    """Each person's countable income as a unit of one, with what a spouse who
    does not apply deems to them."""
    nobody_else = np.zeros(person.count, dtype=bool)
    own_income = countable_income_with(person, period, parameters, nobody_else)
    return own_income + person("ma_eaedc_deemed_spouse_income", period)


def lowest_in_unit(person, candidate, amount, unit):
    """The candidate with the lowest whole-cent amount in each unit."""
    if not np.any(candidate):
        return candidate
    cents = where(candidate, np.rint(amount * 100), np.inf)
    lowest = candidate & (cents == unit.min(cents))
    # The ID decides only between equal amounts.
    return person.get_rank(unit, np.asarray(person.ids), lowest) == 0
