from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.hca.nm_works.eligibility.nm_works_benefit_group_member import (
    parents_in_unit,
)

OWN_INCOME = [
    "nm_works_countable_earned_income",
    "nm_works_countable_unearned_income",
]


def outside_without_status(spm_unit, period):
    person = spm_unit.members
    year = period.this_year
    member = person("nm_works_benefit_group_member", period)
    child = person("nm_works_dependent_child_eligible", period)
    status = person("immigration_status", year)
    undocumented = status == status.possible_values.UNDOCUMENTED
    # Undocumented siblings and the undocumented parents of the case's children.
    children = child & (member | undocumented)
    parents = parents_in_unit(person, year, children)
    return ~member & undocumented & (child | parents)


def nm_works_deemed_income(spm_unit, period, parameters):
    # 8.102.520.13(B) to (D) NMAC.
    person = spm_unit.members
    member = person("nm_works_benefit_group_member", period)
    ineligible = outside_without_status(spm_unit, period)
    p = parameters(period).gov.states.nm.hca.nm_works.income.deductions
    earned = person("nm_works_earned_income_person", period)
    income = max_(earned - p.work_incentive.non_member.amount, 0) + person(
        "tanf_gross_unearned_income", period
    )
    total = spm_unit.sum(where(ineligible, income, 0))
    members = spm_unit.sum(member)
    return total * members / max_(members + spm_unit.sum(ineligible), 1)


class nm_works_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Mexico Works countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/new-mexico/N-M-Admin-Code-SS-8.102.520.12",
        "https://www.law.cornell.edu/regulations/new-mexico/N-M-Admin-Code-SS-8.102.520.13",
    )
    defined_for = StateCode.NM

    def formula(spm_unit, period):
        return add(spm_unit, period, OWN_INCOME)

    def formula_2024_07_01(spm_unit, period, parameters):
        return add(spm_unit, period, OWN_INCOME) + nm_works_deemed_income(
            spm_unit, period, parameters
        )


def floor_nm_works_countable_income(income):
    # The float32 sum can land one representable step below a whole dollar.
    return np.floor(np.nextafter(income, np.inf))
