from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    unlinked_parent,
)


class ak_atap_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Alaska ATAP countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.465&secEnd=7.45.465",
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.480&secEnd=7.45.480",
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.485&secEnd=7.45.485",
    )
    defined_for = StateCode.AK

    def formula(spm_unit, period, parameters):
        # Per 7 AAC 45.480: Work incentive deduction applies per person
        # Per 7 AAC 45.485: Childcare deduction applies at household level
        person = spm_unit.members
        balance = person("ak_atap_countable_earned_income_person", period)
        p = parameters(period).gov.states.ak.dpa.atap.income.deductions
        reported = person("ak_atap_own_support", period)
        allowance = where(reported >= 0, reported, p.own_support)
        if (allowance > 0).any():
            excluded = _excluded_spouse(person, period, parameters)
            balance = max_(balance - where(excluded, allowance, 0), 0)
        outside = person("ak_atap_outside_grown_child", period)
        pupil = person("ak_atap_pupil_earnings_disregarded", period)
        balance = where(outside | pupil, 0, balance)
        person_countable = spm_unit.sum(balance)
        childcare_deduction = spm_unit("ak_atap_childcare_deduction", period)
        return max_(person_countable - childcare_deduction, 0)


def _excluded_spouse(person, period, parameters):
    year = period.this_year
    limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    student = person("is_in_secondary_school", year)
    child = person("age", year) < where(student, limit.student, limit.non_student)
    adult = ~child
    head = adult & person("is_tax_unit_head", year)
    spouse = adult & person("is_tax_unit_spouse", year)
    couple = head | spouse

    # Count only links to children in this SPM unit. A parent of the
    # adult caretaker is not a stepparent under 7 AAC 45.465.
    unit = person.spm_unit.reference_entity.members_entity_id
    parent = person.filled_array(False)
    grandparent = person.filled_array(False)
    for index in co_resident_parent_indices(person, year):
        local = (index >= 0) & (unit[index] == unit)
        parent[index[local & child]] = True
        grandparent[index[local & couple]] = True

    open_child = child & (
        (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    )
    parent |= unlinked_parent(person, year) & person.spm_unit.any(open_child)
    # Follow assistance-unit roles when parent links are absent. Avoid
    # guessing between multiple couples or assigning an unrelated child.
    no_links = ~person.spm_unit.any(has_parent_ids(person, year) | parent)
    parent |= (
        no_links & couple & person.tax_unit.any(child) & person.spm_unit.any(child)
    )
    eligible = person("ak_atap_work_incentive_eligible_person", period)
    qualified = (
        parent & couple & eligible & person("is_citizen_or_legal_immigrant", year)
    )
    partner_unit = person.tax_unit.max(where(qualified, unit, -1))
    return (
        couple
        & ~eligible
        & ~grandparent
        & (person.spm_unit.sum(adult) == 2)
        & person.spm_unit.any(head)
        & person.spm_unit.any(spouse)
        & (partner_unit == unit)
    )
