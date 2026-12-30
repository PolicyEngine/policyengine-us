from policyengine_us.model_api import *


def set_entry_by_month(holder, period, array):
    """Enter a value for a year in each of its months.

    Dispatch separately so an existing monthly input wins only in its own
    month. Each later month starts again with the original yearly array.
    A custom handler also keeps Core from carrying a child's lone monthly
    entry forward when another child supplies a year.
    """
    if period.unit != YEAR:
        return set_input_dispatch_by_period(holder, period, array)
    for month in period.get_subperiods(MONTH):
        set_input_dispatch_by_period(holder, month, array)
