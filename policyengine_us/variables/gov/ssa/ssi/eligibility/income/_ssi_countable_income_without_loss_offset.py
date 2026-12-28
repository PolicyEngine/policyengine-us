from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    supplied_budget_value,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income import (
    ssi_countable_income,
)
from policyengine_us.tools.period_branch import get_override_branch


def ssi_countable_income_without_loss_offset(
    person,
    period,
    parameters,
    sources,
    *,
    state=None,
    earnings_adjustment=0,
    separate_spouse=False,
):
    """Run the monthly SSI budget with each person's barred net loss restored.

    Restore the signed earnings before SSI offsets losses between spouses.
    Run the same couple, spousal and parental deeming, and student exclusions
    on that adjusted income. Keep federal disability and payments on actual
    earnings.
    """
    base = person("ssi_countable_income_monthly", period)
    year = period.this_year
    restored_loss = max_(-add(person, year, sources), 0) if sources else 0
    adjustment = earnings_adjustment + restored_loss
    if state is not None:
        adjustment = where(person.household("state_code", year) == state, adjustment, 0)
    affected = person.household.any(adjustment != 0)
    if not np.any(affected | separate_spouse):
        return base

    # Preserve a supplied total budget as well as supplied tax or earnings inputs.
    if (
        supplied_budget_value(
            person, period, "ssi_countable_income_monthly", "ssi_countable_income"
        )
        is not None
    ):
        return base

    simulation = person.simulation
    branch_name = f"{simulation.branch_name}_ssi_state_budget"
    try:
        branch = get_override_branch(
            simulation,
            branch_name,
            year,
            {
                "ssi_earned_income": person("ssi_earned_income", year) + adjustment,
                "ssi_engaged_in_sga": person("ssi_engaged_in_sga", year),
            },
        )
        state_person = branch.populations["person"]
        adjusted = state_person("ssi_countable_income_monthly", period)
        if np.any(separate_spouse):
            own_budget = ssi_countable_income(
                state_person,
                period,
                parameters,
                earned_income=state_person("ssi_earned_income", period),
                spousal_deemed=0,
            )
            adjusted = where(separate_spouse, own_budget, adjusted)
    finally:
        # Release the copied calculation arrays after reading the state budget.
        simulation.branches.pop(branch_name, None)

    return where(affected | separate_spouse, adjusted, base)
