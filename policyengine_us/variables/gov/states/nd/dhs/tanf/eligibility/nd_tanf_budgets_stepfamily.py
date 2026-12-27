from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_is_outside_household import (
    is_outside_by_ids,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.eligibility.nd_tanf_is_stepparent import (
    is_stepparent_by_ids,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.income.nd_tanf_stepparent_income import (
    income_left,
)
from policyengine_us.variables.gov.states.nd.dhs.tanf.nd_tanf_work_child_care_expenses import (
    deductible_child_care,
    stepparent_pays_child_care,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
)


# Amounts are stored in single precision. The allowance stays under a cent.
MAX_DIFFERENCE = 0.005


def _every_place_is_known(spm_unit, period, parameters):
    """Whether each caretaker is a parent of an eligible child, a stepparent or outside."""
    person = spm_unit.members
    year = period.this_year
    is_caretaker = person("nd_tanf_is_caretaker", period)
    qualifies = person("is_person_demographic_tanf_eligible", period)
    ssi = person("nd_tanf_receives_ssi", period)
    needy = (
        qualifies
        & ~is_caretaker
        & person("nd_tanf_meets_deprivation_requirement", period)
    )
    # A child on SSI makes a parent eligible only as the last child at home.
    eligible_child = where(person.spm_unit.any(needy & ~ssi), needy & ~ssi, needy)
    # Without ids, the caretakers on a child's return count as the parents.
    filer = person("is_tax_unit_head_or_spouse", year)
    presumed = filer & person.tax_unit.any(needy & ~has_parent_ids(person, year))
    known = (
        (linked_child_count(person, year, eligible_child) > 0)
        | presumed
        | is_stepparent_by_ids(person, period, parameters)
        | is_outside_by_ids(person, period)
    )
    return ~spm_unit.any(is_caretaker & ~known)


def _grown_child_counts(spm_unit, period):
    """Whether a grown child at home has a household of their own beside another one,
    or is a dependent whose income the model counts."""
    person = spm_unit.members
    year = period.this_year
    is_caretaker = person("nd_tanf_is_caretaker", period)
    qualifies = person("is_person_demographic_tanf_eligible", period)
    ssi = person("nd_tanf_receives_ssi", period)
    needy = (
        qualifies
        & ~is_caretaker
        & person("nd_tanf_meets_deprivation_requirement", period)
    )
    first, second = co_resident_parent_indices(person, year)
    own_household = (
        person("is_adult", year)
        & ((first >= 0) | (second >= 0))
        & (
            (linked_child_count(person, year, needy) > 0)
            | person("is_pregnant", period)
        )
    )
    theirs = ((first >= 0) & own_household[first]) | (
        (second >= 0) & own_household[second]
    )
    another = spm_unit.any(needy & ~own_household & ~theirs)
    support = max_(person("nd_tanf_child_support_received", period), 0)
    excluded = max_(person("nd_tanf_excluded_child_support", period), 0)
    income = (
        person("nd_tanf_countable_earned_income_person", period)
        + person("nd_tanf_gross_unearned_income", period)
        - min_(support, excluded)
    )
    counted = ~is_caretaker & ~qualifies & ~ssi & (income > 0)
    return spm_unit.any((own_household & ~is_caretaker) | counted) | (
        spm_unit.any(own_household) & another
    )


def _minor_caretaker_beside_adult(spm_unit, period):
    """Whether a caretaker under 18 lives with an adult caretaker."""
    person = spm_unit.members
    is_caretaker = person("nd_tanf_is_caretaker", period)
    is_adult = person("is_adult", period.this_year)
    return spm_unit.any(is_caretaker & ~is_adult) & spm_unit.any(
        is_caretaker & is_adult
    )


def _parent_on_ssi_has_support(spm_unit, period):
    """Whether support is entered for a parent or another caretaker who gets SSI."""
    person = spm_unit.members
    ssi = person("nd_tanf_receives_ssi", period)
    grown_up = person("nd_tanf_is_caretaker", period) | person(
        "is_parent", period.this_year
    )
    support = max_(person("nd_tanf_child_support_received", period), 0)
    excluded = max_(person("nd_tanf_excluded_child_support", period), 0)
    return spm_unit.any(ssi & grown_up & (support > excluded))


def _depends_on_payer_of_child_care(spm_unit, period, parameters):
    """Whether the grant depends on who pays for child care, and nothing shows it.

    Nothing shows it if a stepparent and somebody else in the household have earnings.
    The cost comes off a stepparent's income before the income test, but off a
    parent's only in the grant.
    """
    person = spm_unit.members
    cost = deductible_child_care(spm_unit, period)
    stepparent = is_stepparent_by_ids(person, period, parameters)
    outside = is_outside_by_ids(person, period)
    earns = person("tanf_gross_earned_income", period) > 0
    pays = stepparent_pays_child_care(person, period, stepparent, outside)
    unknown = (cost > 0) & spm_unit.any(earns & stepparent) & ~spm_unit.any(pays)
    if not np.any(unknown):
        return unknown

    # The standard and the income of the household without the people who are left out.
    p = parameters(period).gov.states.nd.dhs.tanf.benefit
    is_caretaker = person("nd_tanf_is_caretaker", period)
    qualifies = person("is_person_demographic_tanf_eligible", period)
    is_child = qualifies & ~is_caretaker
    deprived = person("nd_tanf_meets_deprivation_requirement", period)
    ssi = person("nd_tanf_receives_ssi", period)
    included = ~(ssi | stepparent | outside | (is_child & ~deprived))
    caretakers = min_(spm_unit.sum(is_caretaker & included), 2).astype(int)
    children = min_(spm_unit.sum(is_child & included), p.max_children).astype(int)
    standard = p.standard_of_need[caretakers][children]
    support = max_(person("nd_tanf_child_support_received", period), 0)
    excluded = max_(person("nd_tanf_excluded_child_support", period), 0)
    own_income = (
        person("nd_tanf_countable_earned_income_person", period)
        + person("nd_tanf_gross_unearned_income", period)
        - min_(support, excluded)
    )
    household_income = spm_unit.sum(where(included, own_income, 0))

    def income_with_stepparent(child_care):
        left = income_left(person, period, parameters, stepparent, child_care)
        return household_income + spm_unit.sum(where(stepparent, left, 0))

    if_parent_pays = income_with_stepparent(0)
    if_stepparent_pays = income_with_stepparent(spm_unit.project(cost))
    grant_if_parent_pays = where(
        if_parent_pays < standard, standard - max_(if_parent_pays - cost, 0), 0
    )
    grant_if_stepparent_pays = max_(standard - if_stepparent_pays, 0)
    difference = np.abs(grant_if_parent_pays - grant_if_stepparent_pays)
    return unknown & (difference > MAX_DIFFERENCE)


def _can_leave_people_out(spm_unit, period, parameters):
    person = spm_unit.members
    child_support = person("child_support_expense", period.this_year)
    alimony = person("alimony_expense", period.this_year)
    pays_both = spm_unit.any(child_support > 0) & spm_unit.any(alimony > 0)
    return (
        _every_place_is_known(spm_unit, period, parameters)
        & ~_grown_child_counts(spm_unit, period)
        & ~_minor_caretaker_beside_adult(spm_unit, period)
        & ~_parent_on_ssi_has_support(spm_unit, period)
        & ~pays_both
    )


class nd_tanf_budgets_stepfamily(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Leaves people out of the North Dakota TANF household by parent ids"
    documentation = (
        "Whether a stepparent without an eligible child of their own, a caretaker "
        "outside the household and a child with two able parents at home are left "
        "out. If not, all of them stay in the grant. They stay in unless the ids show "
        "the place of every caretaker: a parent of an eligible child, that parent's "
        "spouse, or neither. They also stay in where the model has a gap of its own, "
        "because the two together would take the grant further from the state's "
        "amount: a grown child at home has a child or a pregnancy of their own beside "
        "another eligible child, or is a dependent with income or with a child, or "
        "the family pays both child support and alimony. The same holds if support is "
        "entered for a parent on SSI, because the model leaves it out even if it is "
        "for a child at home. Enter it for the child. They stay in too if a parent "
        "under 18 files a return beside an adult caretaker: the manual counts a minor "
        "parent as a child of their own parents' household. And they stay in if the "
        "grant depends on who pays for child care, and both a stepparent and somebody "
        "else in the household have earnings. If the stepparent pays, enter what is "
        "left in nd_tanf_stepparent_income and no cost of child care. If the parent "
        "pays, enter nd_tanf_is_stepparent, and nd_tanf_is_left_out_child for a child "
        "of both. Before April 2026 the model "
        "neither counts support received nor deducts the cost of child care, so a "
        "family with one of them stays as it is too."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_05.htm",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_105_40_55.htm",
    )

    def formula(spm_unit, period, parameters):
        unsettled = spm_unit("nd_tanf_unsettled_child_support", period)
        child_care = spm_unit("nd_tanf_work_child_care_expenses", period)
        return (
            (unsettled <= 0)
            & (child_care <= 0)
            & _can_leave_people_out(spm_unit, period, parameters)
        )

    def formula_2026_04_01(spm_unit, period, parameters):
        return _can_leave_people_out(
            spm_unit, period, parameters
        ) & ~_depends_on_payer_of_child_care(spm_unit, period, parameters)
