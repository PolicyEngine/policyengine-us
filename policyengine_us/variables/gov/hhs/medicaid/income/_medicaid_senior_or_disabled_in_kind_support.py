"""In-kind support under Medicaid's rules for aged, blind, or disabled people."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_senior_or_disabled_marital_unearned_income import (
    medicaid_senior_or_disabled_marital_unearned_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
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
    # Colorado (10 CCR 2505-10 8.100.5) and Indiana (IHCPPM 2815.10.00) cap the
    # support at one-third of the federal benefit rate, without SSI's extra $20.
    # NOTE: Colorado values a declared amount at one-third of the recipient's
    # share of the rent. SSI's value stands in for that here.
    ssi = parameters(period).gov.ssa.ssi
    benefit_rate = where(
        person("ssi_couple_computation_applies", period),
        ssi.amount.couple,
        ssi.amount.individual,
    )
    is_capped = np.isin(state, ["CO", "IN"])
    cap = where(is_capped, benefit_rate * ssi.income.ism.pmv_fbr_fraction, np.inf)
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


def monthly_change(new, old):
    """The change in a monthly amount, without rounding.

    Core stores monthly income in single precision, which can move an amount by
    a tenth of a cent. A change under half a cent counts as none, so support
    that alters nothing leaves the amount exactly as it was.
    """
    change = new - old
    return where(np.abs(change) < 0.005, 0, change)


def change_in_ssi_deemed_income(person, period, parameters):
    """The month's change in SSI's spousal deemed income under the state's rule.

    SSI counts in-kind support in the budgets with and without the spouse's
    income (POMS SI 01320.150 B.1.a), so its $20 general exclusion can go to
    support that the state leaves out. Here both budgets hold only the support
    that the state counts, which leaves the exclusion for other income. A
    supplied SSI amount is used as given.
    """
    no_change = np.zeros(person.count)
    ssi_support = person("ssi_in_kind_support_and_maintenance_monthly", period)
    counted = medicaid_senior_or_disabled_in_kind_support(person, period, parameters)
    differs = ssi_support != counted
    if not np.any(differs):
        return no_change
    for name in ["ssi_income_deemed_from_ineligible_spouse", "ssi_countable_income"]:
        if (
            annual_input(person, period, name) is not None
            or monthly_input(person, period, f"{name}_monthly") is not None
        ):
            return no_change

    own_earned = max_(
        person("ssi_earned_income", period).astype(float)
        - person("ssi_blind_or_disabled_working_student_exclusion_monthly", period),
        0,
    )
    own_unearned = person("ssi_unearned_income", period).astype(float)
    spouse_earned = person(
        "ssi_earned_income_deemed_from_ineligible_spouse_monthly", period
    )
    spouse_unearned = person(
        "ssi_unearned_income_deemed_from_ineligible_spouse_monthly", period
    )

    def spouse_adds(support):
        alone = _apply_ssi_exclusions_monthly(
            own_earned, own_unearned + support, parameters, period
        )
        combined = _apply_ssi_exclusions_monthly(
            own_earned + spouse_earned,
            own_unearned + support + spouse_unearned,
            parameters,
            period,
        )
        return max_(combined - alone, 0)

    deemed = person("ssi_income_deemed_from_ineligible_spouse_monthly", period)
    change = monthly_change(spouse_adds(counted), spouse_adds(ssi_support))
    return where(differs & (deemed > 0), change, 0)
