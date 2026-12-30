"""In-kind support under Medicaid's rules for aged, blind, or disabled people."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_senior_or_disabled_marital_unearned_income import (
    medicaid_senior_or_disabled_marital_unearned_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_income,
)


def medicaid_senior_or_disabled_in_kind_support(person, period, parameters):
    """SSI's in-kind support and maintenance for a month, where the state counts it.

    SSI's methods apply (42 CFR 435.601(b)) unless the state's own rule leaves
    the support out or limits it.
    """
    support = person("ssi_in_kind_support_and_maintenance_monthly", period)
    if not np.any(support):
        return support
    state = person.household("state_code_str", period)
    # 10 CCR 2505-10 8.100.5 caps the support at one-third of the federal
    # benefit rate, without the $20 that SSI adds.
    # NOTE: It values a declared amount at one-third of the recipient's share
    # of the rent. SSI's value stands in for that here.
    ssi = parameters(period).gov.ssa.ssi
    benefit_rate = where(
        person("ssi_couple_computation_applies", period),
        ssi.amount.couple,
        ssi.amount.individual,
    )
    cap = where(state == "CO", benefit_rate * ssi.income.ism.pmv_fbr_fraction, np.inf)
    p = parameters(
        period
    ).gov.hhs.medicaid.eligibility.categories.senior_or_disabled.income
    counted = p.counts_in_kind_support[state].astype(bool) * min_(support, cap)
    # Keep the precision, so nobody else in the calculation rounds differently.
    return counted.astype(support.dtype)


def own_income_with_in_kind_support(person, period, support):
    """An applicant's earned and unearned income for a month they have support in.

    The budgets with and without an ineligible spouse's income both start from
    the amounts behind the applicant's own countable income, so the $20 general
    exclusion comes off once (POMS SI 01320.150 B.1.a and SI 01320.400 B.1.e).
    A self-employment loss stays negative, because the balance of one spouse's
    loss comes off the other's earnings (POMS SI 00820.210 B.2.c).
    """
    earned = person("ssi_marital_earned_income", period)
    student_exclusion = _ssi_couple_income(
        person, period, "ssi_blind_or_disabled_working_student_exclusion_monthly"
    )
    unearned = medicaid_senior_or_disabled_marital_unearned_income(person, period)
    return earned - min_(max_(earned, 0), student_exclusion), unearned + support
