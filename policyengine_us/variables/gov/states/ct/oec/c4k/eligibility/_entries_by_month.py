from policyengine_us.model_api import *


def set_entry_by_month(holder, period, array):
    """Enter a value for a year in each of its months.

    Core's own handler does the same. But with that one, an entry for January
    alone also fills the later months as soon as another person in the
    simulation has an entry for the year. With a handler of the variable's own,
    Core leaves those months at the default, as it does without the other
    person.
    """
    set_input_dispatch_by_period(holder, period, array)
