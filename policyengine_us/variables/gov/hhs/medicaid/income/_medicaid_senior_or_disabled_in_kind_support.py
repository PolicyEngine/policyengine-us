"""In-kind support under Medicaid's rules for aged, blind, or disabled people."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_senior_or_disabled_marital_unearned_income import (
    medicaid_in_kind_support,
    medicaid_senior_or_disabled_marital_unearned_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse.ssi_income_deemed_from_ineligible_spouse_monthly import (
    income_deemed_from_ineligible_spouse,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_income,
    _ssi_spouse_index,
    ssi_abd_couple,
)


def medicaid_senior_or_disabled_in_kind_support(
    person, period, parameters, optional_pathway=False
):
    """SSI's in-kind support and maintenance for a month, where the state counts it.

    SSI's methods apply (42 CFR 435.601(b)) unless the state's own rule leaves
    the support out or limits it. Two aged, blind or disabled spouses have one value,
    whatever SSI's citizenship test says of either. `optional_pathway` is true for the
    budget of the optional senior or disabled pathway, which some people enter through
    SSI's group.
    """
    support = person("ssi_in_kind_support_and_maintenance_monthly", period)
    if not np.any(support):
        return support
    couple = ssi_abd_couple(person, period)
    value = medicaid_in_kind_support(person, period, parameters, couple)
    state = person.household("state_code_str", period)
    # Colorado (10 CCR 2505-10 8.100.5) and Indiana (IHCPPM 2815.10.00) cap the
    # support at one-third of the federal benefit rate, without SSI's extra $20.
    # NOTE: Colorado values a declared amount at one-third of the recipient's
    # share of the rent. SSI's value stands in for that here.
    ssi = parameters(period).gov.ssa.ssi
    benefit_rate = where(couple, ssi.amount.couple, ssi.amount.individual)
    is_capped = np.isin(state, ["CO", "IN"])
    cap = where(is_capped, benefit_rate * ssi.income.ism.pmv_fbr_fraction, np.inf)
    p = parameters(
        period
    ).gov.hhs.medicaid.eligibility.categories.senior_or_disabled.income
    counts = p.counts_in_kind_support[state].astype(bool)
    if optional_pathway:
        counts = counts | _tested_as_ssi_group(person, period, parameters)
    counted = counts * min_(value, cap)
    # Keep the precision, so nobody else in the calculation rounds differently.
    return counted.astype(support.dtype)


def _tested_as_ssi_group(person, period, parameters):
    """Whether the optional pathway stands in for Medicaid's group of SSI recipients.

    In a state that covers only SSI recipients, the pathway holds people who fail
    the immigration test, because emergency Medicaid waives the receipt of SSI (42
    U.S.C. 1396b(v)(2)(B)). 42 CFR 435.601(d)(1) lets a state count less income than
    SSI does for optional groups, medically needy people and 209(b) states, but not
    for this group. Two aged, blind or disabled spouses share one budget, so either
    spouse's status decides for both.
    NOTE: Mississippi's Healthier Mississippi test reads this budget too, so it also
    counts the support for these people.
    """
    year = period.this_year
    state = person.household("state_code_str", period)
    covers_others = parameters(
        period
    ).gov.hhs.medicaid.eligibility.categories.senior_or_disabled.covers_non_ssi_recipients[
        state
    ]
    classified = person("medicaid_ssi_recipient_state_classification", year)
    ssi_group_only = ~covers_others.astype(bool) & (
        classified != classified.possible_values.SECTION_209B
    )
    if not np.any(ssi_group_only):
        return ssi_group_only
    fails_test = ~person("is_medicaid_immigration_status_eligible", year)
    spouse = np.maximum(_ssi_spouse_index(person, year), 0)
    shares_budget = ssi_abd_couple(person, period)
    return ssi_group_only & (fails_test | (shares_budget & fails_test[spouse]))


def change_from_in_kind_support(person, period, support, cash_income, spouse_adds):
    """How much support changes the amount that a spouse's income adds in a month.

    `spouse_adds` gives that amount from the applicant's earned and unearned income.
    The budgets with and without the spouse's income both hold the support, so the $20
    general exclusion comes off once (POMS SI 01320.150 B.1.a and SI 01320.400 B.1.e).

    `cash_income` holds the earned and unearned income of the budget without support.
    With support, the applicant's own income is the month's, after any student
    exclusion. A self-employment loss stays negative, because the balance of one
    spouse's loss comes off the other's earnings (POMS SI 00820.210 B.2.c).

    Core stores a month in single precision, so an amount within half a cent of the
    cash budget's is taken as equal, and a change under a hundredth of a cent as
    none. Support that alters nothing then leaves the amount exactly as it was.
    """
    earned = person("ssi_marital_earned_income", period)
    student_exclusion = _ssi_couple_income(
        person, period, "ssi_blind_or_disabled_working_student_exclusion_monthly"
    )
    earned = earned - min_(max_(earned, 0), student_exclusion)
    # The callers use no change for two aged, blind or disabled spouses, who share
    # one budget.
    unearned = medicaid_senior_or_disabled_marital_unearned_income(
        person, period, ssi_abd_couple(person, period)
    )
    cash_earned, cash_unearned = [income.astype(float) for income in cash_income]
    earned, unearned = [
        where(np.abs(own - cash) < 0.005, cash, own)
        for own, cash in ((earned, cash_earned), (unearned, cash_unearned))
    ]
    change = spouse_adds(earned, unearned + support) - spouse_adds(
        cash_earned, cash_unearned
    )
    return where((support > 0) & (np.abs(change) > 1e-4), change, 0)


def ssi_deemed_income_with_counted_support(person, period, parameters):
    """SSI's income deemed from a spouse, with only the support the state counts.

    SSI counts in-kind support in the budgets with and without the spouse's income
    (POMS SI 01320.150 B.1.a), so its $20 general exclusion can go to support that
    the state leaves out. This is SSI's calculation without that support, which leaves
    the exclusion for other income. A supplied SSI amount is used as given.
    """
    name = "ssi_income_deemed_from_ineligible_spouse"
    if period.unit == YEAR:
        supplied = annual_input(person, period, name)
        if supplied is not None:
            return supplied
        # Add the months as Core adds them, in double precision.
        months = [
            ssi_deemed_income_with_counted_support(person, month, parameters)
            for month in period.get_subperiods(MONTH)
        ]
        return sum(month.astype(float) for month in months).astype(months[0].dtype)
    deemed = person(f"{name}_monthly", period)
    ssi_support = person("ssi_in_kind_support_and_maintenance_monthly", period)
    counted = medicaid_senior_or_disabled_in_kind_support(person, period, parameters)
    differs = ssi_support != counted
    if not np.any(differs) or any(
        annual_input(person, period, supplied) is not None
        or monthly_input(person, period, f"{supplied}_monthly") is not None
        for supplied in (name, "ssi_countable_income")
    ):
        return deemed
    recalculated = income_deemed_from_ineligible_spouse(
        person, period, parameters, counted
    )
    return where(differs, recalculated, deemed).astype(deemed.dtype)
