"""An applicant's own income under Medicaid's rules for aged, blind, or disabled people."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_senior_or_disabled_marital_unearned_income import (
    medicaid_senior_or_disabled_marital_unearned_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_income,
    _ssi_couple_total,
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
    p = parameters(
        period
    ).gov.hhs.medicaid.eligibility.categories.senior_or_disabled.income
    in_co = state == "CO"
    if np.any(in_co):
        # 10 CCR 2505-10 8.100.5 caps the support at one-third of the federal
        # benefit rate, without the $20 that SSI adds.
        # NOTE: It values a declared amount at one-third of the recipient's
        # share of the rent. SSI's value stands in for that here.
        ssi = parameters(period).gov.ssa.ssi
        benefit_rate = where(
            person("ssi_couple_computation_applies", period),
            ssi.amount.couple,
            ssi.amount.individual,
        )
        cap = benefit_rate * ssi.income.ism.pmv_fbr_fraction
        support = where(in_co, min_(support, cap), support)
    in_ca = state == "CA"
    if np.any(in_ca):
        # 22 CCR 50509(b) counts in-kind income "only if the entire item of
        # need is provided", so help with housing that the couple also pays for
        # doesn't count.
        year = period.this_year
        own_costs = _ssi_couple_total(
            person, year, add(person, year, ["rent", "real_estate_taxes"])
        ) + add(
            person.spm_unit,
            year,
            ["mortgage_payments", "homeowners_association_fees"],
        )
        support = where(in_ca & (own_costs > 0), 0, support)
    return where(p.counts_in_kind_support[state].astype(bool), support, 0)


def medicaid_senior_or_disabled_own_income(person, period, parameters):
    """The applicant's earned and unearned income for the couple budgets of a month.

    The budgets with and without an ineligible spouse's income both start from
    these amounts, which are the ones behind the applicant's own countable
    income, so the $20 general exclusion comes off once (POMS SI 01320.150
    B.1.a and SI 01320.400 B.1.e). A supplied ssi_marital_earned_income or
    ssi_marital_unearned_income is used as given.

    A self-employment loss stays negative, because the balance of one spouse's
    loss comes off the other's earnings (POMS SI 00820.210 B.2.c).
    """
    earned = person("ssi_marital_earned_income", period)
    # Missouri subtracts school expenses "as paid" in place of SSI's student
    # exclusion (MHABD Manual 0805.015.25, 13 CSR 40-2.200(2)(C)).
    # NOTE: Those expenses are not modeled, and the applicant's own countable
    # income there still takes SSI's exclusion.
    student_exclusion = where(
        person.household("state_code_str", period) == "MO",
        0,
        _ssi_couple_income(
            person, period, "ssi_blind_or_disabled_working_student_exclusion_monthly"
        ),
    )
    earned = earned - min_(max_(earned, 0), student_exclusion)
    unearned = medicaid_senior_or_disabled_marital_unearned_income(
        person, period
    ) + medicaid_senior_or_disabled_in_kind_support(person, period, parameters)
    return earned, unearned
