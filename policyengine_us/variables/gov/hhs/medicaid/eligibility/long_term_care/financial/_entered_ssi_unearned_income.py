from policyengine_us.model_api import *
from policyengine_us.tools.ltss_mn_inputs import _is_var_reformed


def sources_added_to_entered_ssi_unearned_income(
    person, period: Period, parameters
) -> list:
    """
    Returns the sources the long-term care screen adds to an entered
    ssi_unearned_income: the ones SSI excludes, interest and dividends since
    July 2004 (42 U.S.C. 1382a(b)(23), 20 CFR 416.1124(c)(22)).

    An entered amount is SSI's unearned income, which leaves those sources
    out. Each state's long-term care rule decides whether they count, so the
    screen adds them to the entered amount as it sums them by source.

    Returns an empty list when the amount is not entered for the year, and
    when a reform changes ssi_unearned_income or SSI's source lists, which
    keep the treatment they had.
    """
    simulation = getattr(person, "simulation", None)
    if simulation is None:
        return []
    holder = person.get_holder("ssi_unearned_income")
    branch_name = getattr(simulation, "branch_name", "default")
    if holder is None or period not in holder.get_input_periods(
        branch_name=branch_name
    ):
        return []
    income = parameters(period).gov.ssa.ssi.income
    sources = list(income.sources.unearned)
    excluded = list(income.exclusions.unearned_sources)
    system = simulation.tax_benefit_system
    from policyengine_us.system import system as baseline_system

    if system is not baseline_system:
        variable = system.variables.get("ssi_unearned_income")
        baseline_variable = baseline_system.variables.get("ssi_unearned_income")
        baseline_income = baseline_system.get_parameters_at_instant(
            period
        ).gov.ssa.ssi.income
        if (
            variable is None
            or baseline_variable is None
            or _is_var_reformed(system, "ssi_unearned_income", period_obj=period)
            or variable.definition_period != baseline_variable.definition_period
            or sources != list(baseline_income.sources.unearned)
            or excluded != list(baseline_income.exclusions.unearned_sources)
        ):
            return []
    return [source for source in excluded if source not in sources]
