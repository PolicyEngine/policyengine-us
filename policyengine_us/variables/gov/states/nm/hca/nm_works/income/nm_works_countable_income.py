from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._military_pension import (
    counted_military_pension,
)
from policyengine_us.variables.gov.states.nm.hca.nm_works.eligibility.nm_works_eligible_group_member import (
    ineligible_noncitizen,
    support_through_noncitizen,
)

OWN_INCOME = [
    "nm_works_countable_earned_income",
    "nm_works_countable_unearned_income",
]


def nm_works_deemed_income(spm_unit, period, parameters):
    # 8.102.520.13(B) to (D) NMAC, the same text since November 15, 2007.
    person = spm_unit.members
    ineligible = ineligible_noncitizen(person, period, parameters)
    p = parameters(period).gov.states.nm.hca.nm_works.income.deductions
    earned = person("nm_works_earned_income_person", period)
    # nm_works_countable_unearned_income counts the child support.
    unearned = person(
        "tanf_gross_unearned_income", period
    ) - support_through_noncitizen(person, period, parameters)
    unearned = unearned + counted_military_pension(person, period) / MONTHS_IN_YEAR
    income = max_(earned - p.work_incentive.non_member.amount, 0) + unearned
    total = spm_unit.sum(where(ineligible, income, 0))
    members = spm_unit.sum(person("nm_works_eligible_group_member", period))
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

    def formula(spm_unit, period, parameters):
        return add(spm_unit, period, OWN_INCOME) + nm_works_deemed_income(
            spm_unit, period, parameters
        )


def floor_nm_works_countable_income(income):
    # Float32 earnings less float32 deductions can land a fiftieth of a cent below a
    # whole dollar. A twelfth of a yearly amount, halved, moves in steps of 1/24 cent.
    return np.floor(income.astype(np.float64) + 0.0002)
