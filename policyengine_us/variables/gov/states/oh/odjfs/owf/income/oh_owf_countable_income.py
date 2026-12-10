from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    has_parent_ids,
    is_parent_of_any,
)


class oh_owf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Ohio OWF countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-5107.02",  # (G)
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20",  # (H)(2)
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20.2",  # (A)(4), (C)
        "https://www.govinfo.gov/content/pkg/FR-1997-03-10/pdf/97-5731.pdf#page=2",
    )

    def formula(spm_unit, period, parameters):
        earned = add(spm_unit, period, ["tanf_gross_earned_income"])
        unearned = add(spm_unit, period, ["tanf_gross_unearned_income"])
        return _countable_earned(earned, period, parameters) + unearned

    def formula_2021_02_01(spm_unit, period, parameters):
        person = spm_unit.members
        earned = person("tanf_gross_earned_income", period)
        unearned = person("tanf_gross_unearned_income", period)
        citizenship = person("oh_owf_immigration_status_eligible", period)
        year = period.this_year
        adult = person("is_adult", year)
        dependent = person("is_tax_unit_dependent", year)
        filer = person("is_tax_unit_head_or_spouse", year)
        age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        in_school = person("is_in_secondary_school", period)
        child = citizenship & (
            person("age", year)
            < where(in_school, age_limit.student, age_limit.non_student)
        )
        parent = is_parent_of_any(person, year, child)
        # In households without links for the child, use the child's tax filers.
        unlinked_child = child & dependent & ~has_parent_ids(person, year)
        inferred_parent = adult & filer & person.tax_unit.any(unlinked_child)
        excluded_parent = ~citizenship & (parent | inferred_parent)

        allocated = _allocated_parent_income(
            person, period, earned, unearned, ~citizenship & dependent & ~filer, filer
        )
        group_earned = spm_unit.sum(where(excluded_parent, 0, earned))
        group_unearned = spm_unit.sum(where(excluded_parent, allocated, unearned))
        return _countable_earned(group_earned, period, parameters) + group_unearned


def _countable_earned(earned, period, parameters):
    p = parameters(
        period
    ).gov.states.oh.odjfs.owf.income.deductions.earned_income_disregard
    remainder = max_(earned - p.flat_amount, 0)
    return max_(remainder * (1 - p.percentage_of_disregard), 0)


def _allocated_parent_income(
    person, period, earned, unearned, excluded_dependent, filer
):
    # Only tax dependents who live with the parent and are outside the group
    # add to the allowance. Tax-unit roles identify the modeled claimant.
    households = person.household.reference_entity.members_entity_id
    dependent_count = np.zeros(person.count, dtype=int)
    for member in group_member_indices(person.tax_unit):
        dependent_count += (
            (member >= 0)
            & (households[member] == households)
            & excluded_dependent[member]
        )

    # July 1997 guidelines for Ohio, 62 FR 10857.
    allowance = (7_890 + 2_720 * filer * dependent_count) / MONTHS_IN_YEAR
    # Reported support paid for people outside the home.
    support_paid = add(person, period, ["child_support_expense", "alimony_expense"])
    # OAC 5101:1-23-20.2(C)(2) treats any remainder as unearned income.
    return max_(max_(earned - 90, 0) + unearned - allowance - support_paid, 0)
