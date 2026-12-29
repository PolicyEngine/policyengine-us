from contextlib import contextmanager
from dataclasses import dataclass

from policyengine_us.model_api import *
from policyengine_core.periods import period as make_period
from policyengine_us.variables.gov.usda.snap.income.snap_counts_pay_by_month import (
    entered_pay,
)
from policyengine_us.tools.period_branch import drop_inherited_values, released
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    NEUTRALIZED_BEHAVIORAL_RESPONSE_VARIABLES,
    PRE_RESPONSE_INPUTS,
)

from policyengine_us.variables.household.expense.retirement._ira_supplied_contributions import (
    IRA_CONTRIBUTION_VARIABLES,
)


def user_set_variables(sim, period=None):
    """Names of the variables a counterfactual branch must keep.

    ``sim.input_variables`` lists construction inputs and explicit later inputs
    registered by the US wrappers.
    The IRA contribution variables are also kept when the caller set them
    later through ``set_input`` (core records those in ``_user_input_keys``):
    ``ira_contribution_limit`` reads them as supplied, so a branch that
    deleted them would regenerate a different IRA allocation alongside the
    earnings bump. Other Core-recorded keys are not added here: formulas also call
    ``holder.set_input`` internally (the SSA revenue formulas set
    ``tax_unit_taxable_social_security``), and a branch must recompute those.

    With ``period``, only inputs supplied for that period count (eternal
    inputs apply in every period). Without it, return names across all input
    periods so cache cleanup can preserve other-year inputs too.
    """
    names = set(sim.input_variables)
    keys = getattr(sim, "_user_input_keys", None) or ()
    branches = set(sim._get_visible_branch_names())
    names.update(
        name
        for name, branch, _period in keys
        if name in IRA_CONTRIBUTION_VARIABLES and branch in branches
    )
    if period is None:
        return names
    period = make_period(period)
    return {
        name
        for name, branch, input_period in keys
        if name in names
        and branch in branches
        and (
            input_period == period
            or sim.tax_benefit_system.variables[name].definition_period == ETERNITY
        )
    }


# Behavioral responses to a reform, which each aggregate in
# PRE_RESPONSE_INPUTS adds to its pre-response input. A perturbed branch holds
# them at their values in the simulation.
HELD_BEHAVIORAL_RESPONSE_VARIABLES = NEUTRALIZED_BEHAVIORAL_RESPONSE_VARIABLES


@dataclass
class Perturbation:
    """What a perturbed branch takes from its simulation, read before branching.

    Attributes:
        input_variables: Variables the branch keeps as inputs; it drops the
            rest and recalculates them.
        responses: Behavioral responses to hold at their simulated values.
        raised_values: The raised value of each raised input variable.
        monthly_wages: Month-specific inputs for workers whose pay rises.
    """

    input_variables: set[str]
    responses: dict[str, np.ndarray]
    raised_values: dict[str, np.ndarray]
    monthly_wages: dict[Period, np.ndarray]


def raised_monthly_wages(person, year, increment):
    """Allocate the wage part of the increase only to accepted paid months."""
    variable = "monthly_employment_income"
    selected = entered_pay(person, year, variable) & (increment > 0)
    if not np.any(selected):
        return {}
    selected &= person.spm_unit("snap_counts_pay_by_month", year)
    months = year.get_subperiods(MONTH)
    wages = np.array([person(variable, month) for month in months], dtype=np.float64)
    cents = np.rint(wages * 100)
    total = cents.sum(axis=0)
    selected &= total > 0
    if not np.any(selected):
        return {}
    # Round cumulative shares, then difference them. The final share is
    # the full raise and an unpaid month never absorbs a residual cent.
    share = cents[:, selected].cumsum(axis=0) / total[selected]
    increase = np.rint(np.asarray(increment, dtype=np.float64) * 100)
    cumulative = np.rint(share * np.broadcast_to(increase, total.shape)[selected])
    wages[:, selected] = (
        cents[:, selected] + np.diff(cumulative, axis=0, prepend=0)
    ) / 100
    return dict(zip(months, wages))


def prepare_perturbation(simulation, period, increments) -> Perturbation:
    """Read from ``simulation`` what a branch raising ``increments`` needs.

    Simulations store an aggregate such as ``employment_income`` on its
    pre-response input (``employment_income_before_lsr``), and some programs
    read that input directly; TANF's earned income does. Raising the
    aggregate itself would hide the increase from those programs, so the
    increase goes to the variable that holds the input.

    Everything here is calculated on ``simulation`` before any branch exists,
    so a formula can prepare a perturbation and then open a temporary branch
    in which nothing more is read from the simulation it branched from.
    """
    # US wrappers also register explicit set_input calls after construction,
    # including identification and other inputs set on the measuring branch.
    input_variables = user_set_variables(simulation)
    period_input_variables = user_set_variables(simulation, period)
    variables = simulation.tax_benefit_system.variables
    responses = {
        variable: simulation.person(variable, period)
        for variable in HELD_BEHAVIORAL_RESPONSE_VARIABLES
        if not variables[variable].is_neutralized
    }
    raised_values = {}
    for variable, increment in increments.items():
        if variable not in period_input_variables:
            variable = PRE_RESPONSE_INPUTS.get(variable, variable)
        raised_values[variable] = simulation.calculate(variable, period) + increment
    if "capital_gains" in increments and "long_term_capital_gains" in increments:
        # Raising both can turn a missing total into a nonzero amount or
        # bring an entered loss to zero. Keep each person's original choice
        # of total or components while measuring the tax on the rise.
        responses["uses_entered_capital_gains"] = simulation.person(
            "uses_entered_capital_gains", period
        )
    monthly_wages = {}
    if (
        "monthly_employment_income" in input_variables
        and "employment_income" in increments
    ):
        monthly_wages = raised_monthly_wages(
            simulation.person, make_period(period), increments["employment_income"]
        )
    return Perturbation(input_variables, responses, raised_values, monthly_wages)


def apply_perturbation(branch, period, perturbation: Perturbation) -> None:
    """Give ``branch`` the inputs ``perturbation`` describes.

    The branch keeps its simulation's inputs and recomputes everything else,
    so it matches a fresh simulation of the same households with the raised
    inputs.
    """
    for variable in branch.tax_benefit_system.variables:
        if variable not in perturbation.input_variables:
            branch.delete_arrays(variable)
    # The name filter above must retain inputs for every supplied period.
    # Keep only their actual input keys, rather than other-period caches.
    drop_inherited_values(branch)
    for variable, response in perturbation.responses.items():
        branch.set_input(variable, period, response)
    for variable, value in perturbation.raised_values.items():
        # The branch still holds the base values cached for the months of
        # the period, which monthly programs such as TANF read.
        branch.delete_arrays(variable, period)
        branch.set_input(variable, period, value)
    for month, wages in perturbation.monthly_wages.items():
        branch.set_input("monthly_employment_income", month, wages)


@contextmanager
def perturbed_branch(simulation, period, branch_name, increments):
    """Branch, for one ``with`` block, in which each of ``increments`` rises.

    The branch holds behavioral responses to a reform at their values in the
    simulation, so a rate measured in a reformed simulation with labor supply
    or capital gains elasticities excludes any response to the increase
    itself. Recomputing them would scale the response with the raised
    pre-response input (a substitution response of -2.5% of earnings turns a
    $1,000 raise into $975 of wages). Responses neutralized in the
    simulation, as in the behavioral response measurement branches, are zero
    in both.

    The branch is opened with ``simulation.temporary_branch``, after
    everything the branch needs has been read from ``simulation``. A
    simulation that keeps its branches holds it only while the block runs,
    and drops it when the block ends, even when a calculation in it raises;
    a read-only simulation never keeps it. Either way the branch is then
    emptied (see ``release_branch``).

    Args:
        simulation: The simulation to branch from.
        period: The period whose inputs rise.
        branch_name: Name of the branch.
        increments: Person-level increase for each raised variable.

    Yields:
        The branch.

    Raises:
        ValueError: ``branch_name`` is the simulation's own branch name, or
            the name of a branch it holds (see ``temporary_branch``).
    """
    perturbation = prepare_perturbation(simulation, period, increments)
    with released(simulation.temporary_branch(branch_name)) as branch:
        apply_perturbation(branch, period, perturbation)
        yield branch


def create_perturbed_branch(simulation, period, branch_name, increments):
    """A branch raised as ``perturbed_branch`` raises it, kept after the call.

    Formulas use ``perturbed_branch``, which removes its branch itself. This
    makes the branch with ``get_branch`` and returns it, for tests that need
    it after the call; the caller removes it from ``simulation.branches``.
    Unlike ``perturbed_branch`` it doesn't refuse the simulation's own branch
    name or a name it holds: ``get_branch`` then returns that simulation or
    branch, whose inputs this changes.
    """
    perturbation = prepare_perturbation(simulation, period, increments)
    branch = simulation.get_branch(branch_name)
    apply_perturbation(branch, period, perturbation)
    return branch


def earnings_increments(person, period, increase):
    """Split an earnings increase across wages and self-employment income.

    Follows each person's current mix of wages, non-SSTB and SSTB
    self-employment income, putting the increase on wages when the person
    has no positive earnings.
    """
    self_employment_income = max_(0, person("self_employment_income", period))
    sstb_self_employment_income = max_(0, person("sstb_self_employment_income", period))
    total_self_employment_income = self_employment_income + sstb_self_employment_income
    non_sstb_share = np.divide(
        self_employment_income,
        total_self_employment_income,
        out=np.ones_like(total_self_employment_income, dtype=np.float64),
        where=total_self_employment_income > 0,
    )
    wage_share = person("emp_self_emp_ratio", period)
    self_employment_increase = increase * (1 - wage_share)
    return {
        "employment_income": increase * wage_share,
        "self_employment_income": self_employment_increase * non_sstb_share,
        "sstb_self_employment_income": self_employment_increase * (1 - non_sstb_share),
    }


def marginal_earnings_change(person, period, parameters, measure, branch_prefix):
    """Change in ``measure`` per dollar of additional earnings, for each adult.

    For each of the first ``simulation.marginal_tax_rate_adults`` adults in
    every household, ranked by market income, a branch raises that adult's
    earnings by ``simulation.marginal_tax_rate_delta`` and records how much
    ``measure`` changes per dollar.

    Args:
        person: The person entity.
        period: The simulation period.
        parameters: The parameter tree.
        measure: Function of a person population returning a person-level
            array, e.g. the person's household net income.
        branch_prefix: Unique prefix for branch names to avoid conflicts.

    Returns:
        A tuple of the change per dollar for each measured adult (zero for
        everyone else) and a mask of the measured adults.
    """
    delta = parameters(period).simulation.marginal_tax_rate_delta
    adult_count = parameters(period).simulation.marginal_tax_rate_adults
    simulation = person.simulation
    base = measure(person)
    adult_indexes = person("adult_earnings_index", period)
    change = np.zeros(person.count, dtype=np.float32)
    measured = np.zeros(person.count, dtype=bool)
    for adult_index in range(1, 1 + adult_count):
        branch_name = f"{branch_prefix}_for_adult_{adult_index}"
        mask = adult_index == adult_indexes
        with perturbed_branch(
            simulation,
            period,
            branch_name,
            earnings_increments(person, period, mask * delta),
        ) as branch:
            alt = measure(branch.person)
        change += where(mask, (alt - base) / delta, 0)
        measured |= mask
    return change, measured


def compute_component_mtr(person, period, parameters, tax_variable, branch_prefix):
    """Compute the marginal tax rate for a specific tax component.

    Uses the same counterfactual branch as marginal_tax_rate: raises earnings
    by delta and measures the change in the given tax_unit-level tax
    variable, aggregated to the household level for consistency with how
    marginal_tax_rate uses household_net_income.

    Args:
        person: The person entity.
        period: The simulation period.
        parameters: The parameter tree.
        tax_variable: Name of the tax_unit variable to measure
            (e.g. "income_tax", "state_income_tax", "employee_payroll_tax").
        branch_prefix: Unique prefix for branch names to avoid conflicts.

    Returns:
        Array of marginal tax rates per person.
    """

    def household_tax(population):
        is_head = population("is_tax_unit_head", period)
        return population.household.sum(
            population.tax_unit(tax_variable, period) * is_head
        )

    change, _ = marginal_earnings_change(
        person, period, parameters, household_tax, branch_prefix
    )
    return change
