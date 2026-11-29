from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import get_override_branch


def ssi_countable_income_without_loss_offset(
    person, period, parameters, sources, *, state=None
):
    """Run the monthly SSI budget with each person's barred net loss restored.

    Restore the signed earnings before SSI offsets losses between spouses.
    Run the same couple, spousal and parental deeming, and student exclusions
    on that adjusted income. Keep federal disability and payments on actual
    earnings.
    """
    base = person("ssi_countable_income_monthly", period)
    if not sources:
        return base

    year = period.this_year
    restored_loss = max_(-add(person, year, sources), 0)
    if state is not None:
        restored_loss = where(
            person.household("state_code", year) == state, restored_loss, 0
        )
    affected = person.household.any(restored_loss > 0)
    if not np.any(affected):
        return base

    simulation = person.simulation
    branch_name = f"{simulation.branch_name}_ssi_state_budget"
    try:
        branch = get_override_branch(
            simulation,
            branch_name,
            year,
            {
                "ssi_earned_income": person("ssi_earned_income", year) + restored_loss,
                "ssi_engaged_in_sga": person("ssi_engaged_in_sga", year),
            },
        )
        adjusted = branch.populations["person"]("ssi_countable_income_monthly", period)
    finally:
        # Release the copied calculation arrays after reading the state budget.
        simulation.branches.pop(branch_name, None)

    return where(affected, adjusted, base)
