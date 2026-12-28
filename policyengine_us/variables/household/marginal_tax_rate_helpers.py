from policyengine_us.model_api import *
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    NEUTRALIZED_BEHAVIORAL_RESPONSE_VARIABLES,
    PRE_RESPONSE_INPUTS,
)

HELD_BEHAVIORAL_RESPONSE_VARIABLES = (
    *NEUTRALIZED_BEHAVIORAL_RESPONSE_VARIABLES,
    "weekly_hours_worked_behavioural_response",
)


def is_set_input(simulation, variable, period):
    """Whether the simulation was given a value of ``variable`` for ``period``."""
    return any(
        (variable, branch_name, period) in simulation._user_input_keys
        for branch_name in simulation._get_visible_branch_names()
    )


def behavioral_responses_to_hold(person, period):
    """Behavioral responses that a branch with raised earnings must keep.

    Responses are a share of earnings, so recalculating them would turn a
    $1,000 raise into another amount. The branches that measure responses
    neutralize the earnings responses; there is nothing to hold there, and
    calculating the hours response would measure the responses again.
    """
    variables = person.simulation.tax_benefit_system.variables
    if variables["employment_income_behavioral_response"].is_neutralized:
        return {}
    return {
        response: person(response, period)
        for response in HELD_BEHAVIORAL_RESPONSE_VARIABLES
        if not variables[response].is_neutralized
    }


def create_raised_earnings_branch(person, period, branch_name, raises):
    """Branch of the person's simulation in which their earnings are higher.

    The branch keeps the simulation's inputs and behavioral responses, and
    recalculates everything else, so it matches a separate simulation of the
    same households with the higher earnings.

    ``Simulation`` and ``Microsimulation`` store an earnings total such as
    ``employment_income`` under another name (``employment_income_before_lsr``),
    which programs such as TANF read directly. The raise therefore goes on the
    stored input, unless the total itself was set.

    Args:
        person: The person entity of the simulation to branch.
        period: The period whose earnings rise.
        branch_name: Name of the branch; the caller deletes it when done.
        raises: Person-level increase for each earnings total.

    Returns:
        The branch simulation.
    """
    simulation = person.simulation
    raised_inputs = {}
    for total, increase in raises.items():
        variable = (
            total
            if is_set_input(simulation, total, period)
            else PRE_RESPONSE_INPUTS[total]
        )
        raised_inputs[variable] = person(variable, period) + increase
    responses = behavioral_responses_to_hold(person, period)

    branch = simulation.get_branch(branch_name)
    for variable in simulation.tax_benefit_system.variables:
        if variable not in simulation.input_variables:
            branch.delete_arrays(variable)
    for total in raises:
        # Remove the values before the raise, including those of each month.
        branch.delete_arrays(total, period)
        branch.delete_arrays(PRE_RESPONSE_INPUTS[total], period)
    for variable, value in {**responses, **raised_inputs}.items():
        branch.set_input(variable, period, value)
    return branch


def split_raise(person, period, increase):
    """Split a raise across earnings totals in proportion to current earnings.

    The whole raise goes to wages for people without positive earnings.
    """
    self_employment_income = max_(0, person("self_employment_income", period))
    sstb_self_employment_income = max_(0, person("sstb_self_employment_income", period))
    total_self_employment_income = self_employment_income + sstb_self_employment_income
    non_sstb_share = np.divide(
        self_employment_income,
        total_self_employment_income,
        out=np.ones_like(total_self_employment_income),
        where=total_self_employment_income > 0,
    )
    wage_share = person("emp_self_emp_ratio", period)
    self_employment_raise = increase * (1 - wage_share)
    return {
        "employment_income": increase * wage_share,
        "self_employment_income": self_employment_raise * non_sstb_share,
        "sstb_self_employment_income": self_employment_raise * (1 - non_sstb_share),
    }


def change_per_dollar_earned(person, period, parameters, measure, branch_prefix):
    """Change in ``measure`` per dollar of additional earnings, for each adult.

    For each of the first ``simulation.marginal_tax_rate_adults`` adults in
    every household, ranked by earnings, a branch raises that adult's earnings
    by ``simulation.marginal_tax_rate_delta``.

    Args:
        person: The person entity.
        period: The simulation period.
        parameters: The parameter tree.
        measure: Function of a person entity returning a person-level array,
            such as each person's household net income.
        branch_prefix: Unique prefix for branch names to avoid conflicts.

    Returns:
        The change per dollar for each measured adult, zero for everyone else,
        and a mask of the measured adults.
    """
    p = parameters(period).simulation
    delta = p.marginal_tax_rate_delta
    simulation = person.simulation
    base = measure(person)
    adult_indexes = person("adult_earnings_index", period)
    change = np.zeros(person.count, dtype=np.float32)
    measured = np.zeros(person.count, dtype=bool)
    for adult_index in range(1, 1 + p.marginal_tax_rate_adults):
        branch_name = f"{branch_prefix}_for_adult_{adult_index}"
        mask = adult_index == adult_indexes
        raises = split_raise(person, period, mask * delta)
        branch = create_raised_earnings_branch(person, period, branch_name, raises)
        change += where(mask, (measure(branch.person) - base) / delta, 0)
        measured |= mask
        del simulation.branches[branch_name]
    return change, measured


def compute_net_income_mtr(
    person, period, parameters, net_income_variable, branch_prefix
):
    """Compute the share of a raise that does not increase household net income.

    Args:
        person: The person entity.
        period: The simulation period.
        parameters: The parameter tree.
        net_income_variable: Name of the household variable to measure.
        branch_prefix: Unique prefix for branch names to avoid conflicts.

    Returns:
        Array of marginal tax rates per person.
    """
    change, measured = change_per_dollar_earned(
        person,
        period,
        parameters,
        lambda people: people.household(net_income_variable, period),
        branch_prefix,
    )
    return where(measured, 1 - change, 0)


def compute_component_mtr(person, period, parameters, tax_variable, branch_prefix):
    """Compute the marginal tax rate for a specific tax component.

    Measures the change in the given tax_unit-level tax variable, aggregated
    to the household level for consistency with how marginal_tax_rate uses
    household_net_income.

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

    def household_tax(people):
        is_head = people("is_tax_unit_head", period)
        return people.household.sum(people.tax_unit(tax_variable, period) * is_head)

    change, _ = change_per_dollar_earned(
        person, period, parameters, household_tax, branch_prefix
    )
    return change
