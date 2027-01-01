from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
    possible_parent,
)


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
        own = earned + unearned - min_(support, max_(unearned, 0))
        siblings, relatives = _income_left_out_for_status(person, period, parameters)
        outside = person("la_fitap_outside_filing_unit", period) | relatives
        # A brother's or sister's own support is their income too (LAC 1229(G)).
        theirs = spm_unit.sum(
            where(outside, own, 0) + where(siblings, earned + unearned, 0)
        )
        # Back to cents, so that the subtraction leaves no float digits
        # that would cost a dollar when the deficit is rounded down.
        rest = np.round(countable.astype(np.float64) - theirs, 2)
        return where(theirs != 0, max_(rest, 0), countable)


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
    may_have_child = (
        (linked_child_count(person, year) > 0)
        | possible_parent(person, year)
        | (
            person("is_tax_unit_head_or_spouse", year)
            & (person.tax_unit.nb_persons() > 1)
        )
    )
    first, second = co_resident_parent_indices(person, year)
    parent_1 = person("parent_1_id", year)
    parent_2 = person("parent_2_id", year)
    parents_elsewhere = (
        (parent_1 != 0)
        & (parent_2 != 0)
        & (parent_1 != parent_2)
        & (first < 0)
        & (second < 0)
    )
    family = person.spm_unit
    no_parent_home = family.any(child) & ~family.any(child & ~parents_elsewhere)
    return lacks & young & ~may_have_child, lacks & ~young & no_parent_home
