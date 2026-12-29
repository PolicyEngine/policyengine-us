import numpy as np

from policyengine_us.tools.general import has_input_for_period


def reported_person_input(person, variable, period):
    """Which people have an entry of their own, a zero included.

    Only for an input whose default is -0.0, such as
    pre_subsidy_childcare_expenses: Core fills the people left out with it.
    """
    return has_input_for_period(person.simulation, variable, period) & ~np.signbit(
        person(variable, period)
    )
