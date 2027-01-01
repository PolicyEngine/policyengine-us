from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    supplied_budget_value,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income import (
    ssi_countable_income,
)
from policyengine_us.tools.period_branch import temporary_override_branch


def ssi_countable_income_without_loss_offset(
    person,
    period,
    parameters,
    sources,
    *,
    state=None,
    earnings_adjustment=0,
    separate_spouse=False,
    ssi_payment=None,
):
    """Run the monthly SSI budget with each person's barred net loss restored.

    Restore the signed earnings before SSI offsets losses between spouses.
    Run the same couple, spousal and parental deeming, and student exclusions
    on that adjusted income. Keep federal disability and payments on actual
    earnings.

    ``ssi_payment`` is for a state that counts the SSI payment as unearned
    income and doesn't count support in kind. Pass both spouses' payments
    together for an eligible couple.
    """
    # Preserve a supplied total budget as well as supplied tax or earnings inputs.
    supplied = supplied_budget_value(
        person, period, "ssi_countable_income_monthly", "ssi_countable_income"
    )
    if supplied is not None:
        if ssi_payment is None:
            return person("ssi_countable_income_monthly", period)
        # A supplied total above zero holds the support in kind and is what the
        # general exclusion left, so only a zero leaves the exclusion to the SSI
        # payment.
        exclusion = parameters(period).gov.ssa.ssi.income.exclusions.general
        in_kind_support = person("ssi_in_kind_support_and_maintenance_monthly", period)
        not_counted = where(supplied > 0, in_kind_support, exclusion)
        share = where(person("ssi_couple_computation_applies", period), 0.5, 1)
        return max_(supplied + share * (ssi_payment - not_counted), 0)

    def budget(member):
        if ssi_payment is None:
            return member("ssi_countable_income_monthly", period)
        unearned = member("ssi_marital_unearned_income", period) + ssi_payment
        return ssi_countable_income(
            member, period, parameters, unearned_income=unearned, in_kind_support=0
        )

    base = budget(person)
    year = period.this_year
    restored_loss = max_(-add(person, year, sources), 0) if sources else 0
    adjustment = earnings_adjustment + restored_loss
    if state is not None:
        adjustment = where(person.household("state_code", year) == state, adjustment, 0)
    affected = person.household.any(adjustment != 0)
    if not np.any(affected | separate_spouse):
        return base

    simulation = person.simulation
    with temporary_override_branch(
        simulation,
        f"{simulation.branch_name}_ssi_state_budget",
        year,
        {
            "ssi_earned_income": person("ssi_earned_income", year) + adjustment,
            "ssi_engaged_in_sga": person("ssi_engaged_in_sga", year),
        },
    ) as branch:
        state_person = branch.populations["person"]
        adjusted = budget(state_person)
        if np.any(separate_spouse):
            own_budget = ssi_countable_income(
                state_person,
                period,
                parameters,
                earned_income=state_person("ssi_earned_income", period),
                spousal_deemed=0,
            )
            adjusted = where(separate_spouse, own_budget, adjusted)

    return where(affected | separate_spouse, adjusted, base)
