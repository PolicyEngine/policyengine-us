"""Switch and input lookups shared by Stage 1 and the retirement formulas.

On the default tree the calculation hook checks only whether the switch
is ever on. On other trees it reads the switch for watched variables on
the same day as their formulas. A change dated after January 1 applies
from the next January 1, because annual formulas read the switch on the
first day of their year.

With the switch off, the retirement base checks stored data-year inputs
only when the branch holds at least one.
"""

from policyengine_core.errors import ParameterNotFoundError
from policyengine_core.periods import period as to_period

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


def projection_on(parameters, period):
    """The switch for ``period``, read from ``parameters`` (a formula's
    ``parameters``, or a function of the same kind). A tree without it, such
    as a reduced test tree, has it off. So does a period whose first day no
    date can hold, such as the year 10000: no parameter has a value there and
    main reads none, so the switch is not read and the request is answered as
    on main."""
    try:
        to_period(period).start.date
    except (ValueError, OverflowError):
        return False
    try:
        return bool(
            parameters(
                period
            ).gov.simulation.project_reported_social_security_retirement
        )
    except (AttributeError, ParameterNotFoundError):
        return False


def switch_ever_on(simulation):
    """Whether any dated value is on. A tree without the switch has it off."""
    try:
        switch = simulation.tax_benefit_system.parameters.gov.simulation
        switch = switch.project_reported_social_security_retirement
    except (AttributeError, ParameterNotFoundError):
        return False
    return any(entry.value for entry in switch.values_list)


def stores_data_year_input(simulation):
    """Whether this branch reads an input of any data-year variable, for any
    period."""
    return any(
        simulation.get_holder(name).get_input_periods(simulation.branch_name)
        for name in DATA_YEAR_INPUTS
    )
