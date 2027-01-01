"""Switch and input lookups shared by Stage 1 and the retirement formulas.

On the default tree the calculation hook checks only whether the switch
is ever on. On other trees it reads the switch for watched variables on
the same day as their formulas: January 1 of the year a request in months
(one month or several) starts in, and the first day of any other period.
So a change dated after January 1 applies to calendar years and to
requests in months from the next January 1, and to a period in years
that starts on or after the change, such as the year from July
(``year:2029-07``), from that period's start.

With the switch off, the retirement base checks stored data-year inputs
only when the branch holds a value of one that isn't the input's default.
"""

from functools import cache

import numpy as np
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
        "social_security_retirement_grown",
        "social_security_retirement_grown_from_data_year",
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


@cache
def _tree_reader():
    # Imported on first use: policyengine_us.spm imports the module that
    # imports this one.
    from policyengine_us.spm import parameters_without_detaching

    return parameters_without_detaching


def read_tree(simulation):
    """The parameter tree ``simulation`` reads, without taking a private copy
    of a tree it borrows, as reading ``parameters`` does while a reform is
    being applied. For reads only."""
    return _tree_reader()(simulation.tax_benefit_system)


def switch_ever_on(simulation):
    """Whether any dated value is on. A tree without the switch has it off."""
    try:
        switch = read_tree(simulation).gov.simulation
        switch = switch.project_reported_social_security_retirement
    except (AttributeError, ParameterNotFoundError):
        return False
    return any(entry.value for entry in switch.values_list)


def stores_data_year_input(simulation):
    """Whether this branch reads an input of any data-year variable, for any
    period, that holds a value other than the variable's default, which is what
    policyengine.org's API stores for a blank entry."""
    branch_name = simulation.branch_name
    for name in DATA_YEAR_INPUTS:
        holder = simulation.get_holder(name)
        for period in holder.get_input_periods(branch_name):
            stored = np.asarray(holder.get_array(period, branch_name))
            if np.any(stored != holder.variable.default_value):
                return True
    return False
