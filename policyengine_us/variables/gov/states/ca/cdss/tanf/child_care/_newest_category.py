from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.rates.ne_child_care_subsidy_authorized_weekly_hours import (
    input_rows,
)


def newest_category(person, name, period):
    """The category entered for each child for the month, or the newest before it.

    Core carries an entry to later months, until anyone in the simulation enters
    a newer one. The others then get the default, so read each child's entries.
    """
    simulation = person.simulation
    holder = simulation.get_holder(name)

    def categories(month):
        return np.asarray(person(name, month).decode_to_str()).astype(str)

    earlier = [
        month
        for month in holder.get_input_periods(simulation.branch_name)
        if month.start <= period.start
    ]
    if not earlier:
        return categories(period)
    default = holder.variable.default_value.name
    newest = np.full(person.count, default)
    for month in sorted(earlier, key=lambda month: month.start):
        category = categories(month)
        entered = input_rows(person, name, month, category != default)
        newest = np.where(entered, category, newest)
    return newest
