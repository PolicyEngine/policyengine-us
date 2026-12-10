"""What the data-year projection runs with its switch off.

With ``gov.simulation.project_reported_social_security_retirement`` off, a
run is main's run, and this module holds the only code the projection adds
to it: a read of the switch, and a lookup of whether any data-year input is
stored. Nothing in ``data_year_projection`` runs then, except its check of
stored data-year inputs (``check_switch_off_inputs``), and only where one is
stored.
"""

from policyengine_core.errors import ParameterNotFoundError
from policyengine_core.periods import period as to_period
from policyengine_core.simulations.simulation import _untraced

DATA_YEAR_INPUTS = (
    "social_security_retirement_data_year",
    "social_security_retirement_data_year_reported",
    "social_security_retirement_data_year_age",
)
# The variables that pay or describe the retirement amount, checked against
# the projection's input contract as they are calculated with the switch on.
WATCHED = frozenset(
    {
        "social_security_retirement",
        "social_security_retirement_base",
        "social_security_retirement_projected",
        "social_security_retirement_projected_from_data_year",
        "social_security_retirement_data_year_pia",
    }
)


def projection_on(parameters):
    """The switch in a parameter tree at one instant. A tree without it, such
    as a reduced test tree, has it off."""
    try:
        return bool(
            parameters.gov.simulation.project_reported_social_security_retirement
        )
    except (AttributeError, ParameterNotFoundError):
        return False


def projection_on_at_start(simulation, period):
    """The switch on the first day of ``period``, read once and untraced: a
    check of the run, not a read by the formula being traced."""
    instant = to_period(period).start
    return projection_on(_untraced(simulation.tax_benefit_system.parameters(instant)))


def stores_data_year_input(simulation):
    """Whether this branch reads an input of any data-year variable, for any
    period."""
    return any(
        simulation.get_holder(name).get_input_periods(simulation.branch_name)
        for name in DATA_YEAR_INPUTS
    )
