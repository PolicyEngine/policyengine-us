from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
    possible_parent,
)


class child_support_for_beneficiary(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Child support held by another person for this beneficiary"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Enter the beneficiary's share of child_support_received reported by "
        "the holder. This share is part of the receipt, not additional income."
    )


class child_support_holder_id(Variable):
    value_type = int
    entity = Person
    label = "Person ID of the holder of this beneficiary's child support"
    definition_period = YEAR
    documentation = "Use a nonzero person_id in the same SPM unit, or zero if unknown."


class la_fitap_filing_unit_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Louisiana FITAP countable income of the filing unit"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.LA
    reference = (
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-67-SS-III-1203",
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-67-SS-III-1229",
        "https://public.powerdms.com/LADCFS/documents/398424",
    )

    def formula(spm_unit, period, parameters):
        # Earlier countable income already reflects the applicable SSI rules.
        return spm_unit("la_fitap_countable_income", period)

    def formula_2018_01_01(spm_unit, period, parameters):
        countable = spm_unit("la_fitap_countable_income", period)
        person = spm_unit.members
        earned = person("la_fitap_earned_income_after_disregard", period)
        unearned = person("tanf_gross_unearned_income", period)
        # B-620-8 counts a child's support whoever reports it.
        support = add(person, period, ["child_support_received"])
        siblings, relatives = _income_left_out_for_status(person, period, parameters)
        outside = person("la_fitap_outside_filing_unit", period) | relatives
        # Enter support on its beneficiary. Without a sibling link, keep
        # treating an outside adult as reporting support for the child.
        if np.any(outside & (support > 0)):
            siblings |= outside & _has_child_sibling(person, period, parameters)
        held_for_child = where(siblings, 0, min_(support, max_(unearned, 0)))
        theirs = spm_unit.sum(
            where(outside | siblings, earned + unearned - held_for_child, 0)
        )
        # B-620-8: move only the named share across the filing unit boundary.
        year = period.this_year
        share = person("child_support_for_beneficiary", year)
        if np.any(share > 0):
            excluded = (outside | siblings) & (held_for_child == 0)
            beneficiary_out = (
                outside
                | ~person("is_citizen_or_legal_immigrant", year)
                | person("la_fitap_ssi_recipient_excluded", period)
            )
            theirs = theirs + spm_unit.sum(
                _support_adjustment(person, year, share, excluded, beneficiary_out)
            )
        # Back to cents, so that the subtraction leaves no float digits
        # that would cost a dollar when the deficit is rounded down.
        rest = np.round(countable.astype(np.float64) - theirs, 2)
        return where(theirs != 0, max_(rest, 0), countable)


def _support_adjustment(person, year, share, excluded, beneficiary_out):
    """Change in excluded support, in monthly dollars, by holder."""
    holder = person("child_support_holder_id", year)
    ids = person("person_id", year)
    assigned = np.zeros(person.count)
    for row in group_member_indices(person.spm_unit):
        holds = (row >= 0) & (holder[row] != 0) & (holder[row] == ids)
        crosses = beneficiary_out[row] != excluded
        assigned += where(holds & crosses, max_(np.rint(share[row] * 100), 0), 0)
    receipts = person("child_support_received", year).astype(np.float64)
    cents = min_(assigned, max_(np.rint(receipts * 100), 0))
    return where(excluded, -cents, cents) / (100 * MONTHS_IN_YEAR)


def _has_child_sibling(person, period, parameters):
    year = period.this_year
    limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    student = person("is_in_secondary_school", period)
    child = person("age", year) < where(student, limit.student, limit.non_student)
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    sibling = np.zeros(person.count, dtype=bool)
    for row in group_member_indices(person.spm_unit):
        shared = ((first != 0) & ((first == first[row]) | (first == second[row]))) | (
            (second != 0) & ((second == first[row]) | (second == second[row]))
        )
        sibling |= (row >= 0) & child[row] & shared
    return sibling


def _income_left_out_for_status(person, period, parameters):
    """People without the needed status whose income isn't the unit's.

    LAC 67:III.1229(G) counts the income of a parent without the status and
    not that of a brother or sister. Whoever may be a parent keeps counting.
    Returns the young people and the adults who raise somebody else's child.
    """
    year = period.this_year
    lacks = ~person("is_citizen_or_legal_immigrant", year) & ~person(
        "la_fitap_ssi_recipient_excluded", period
    )
    if not lacks.any():
        nobody = np.zeros(person.count, dtype=bool)
        return nobody, nobody
    age = person("age", year)
    limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    student = person("is_in_secondary_school", period)
    child = age < where(student, limit.student, limit.non_student)
    # Someone of 18 is a brother or sister in school, or not in the unit.
    young = age < limit.student
    first, second = co_resident_parent_indices(person, year)
    parent_1 = person("parent_1_id", year)
    parent_2 = person("parent_2_id", year)
    complete = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
    # An incomplete link leaves room for a presumed parent only if the
    # child isn't that filer or a known sibling. Check each child separately.
    unlinked = child & ~complete
    may_have_child = linked_child_count(person, year) > 0
    own_row = np.arange(person.count)
    for group, candidate in (
        (person.spm_unit, possible_parent(person, year)),
        (person.tax_unit, person("is_tax_unit_head_or_spouse", year)),
    ):
        for row in group_member_indices(group):
            shared = (
                (parent_1 != 0)
                & ((parent_1 == parent_1[row]) | (parent_1 == parent_2[row]))
            ) | (
                (parent_2 != 0)
                & ((parent_2 == parent_1[row]) | (parent_2 == parent_2[row]))
            )
            other_child = (row >= 0) & (row != own_row) & unlinked[row]
            may_have_child |= candidate & other_child & ~shared
    parents_elsewhere = complete & (first < 0) & (second < 0)
    family = person.spm_unit
    no_parent_home = family.any(child) & ~family.any(child & ~parents_elsewhere)
    return lacks & young & ~may_have_child, lacks & ~young & no_parent_home
