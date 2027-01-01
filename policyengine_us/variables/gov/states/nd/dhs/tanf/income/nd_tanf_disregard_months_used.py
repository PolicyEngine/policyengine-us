from policyengine_core.holders.helpers import get_input_branch, get_stored_input

from policyengine_us.model_api import *


class nd_tanf_disregard_months_used(Variable):
    value_type = int
    entity = Person
    label = "Months of North Dakota TANF earned income disregard already used"
    definition_period = MONTH
    quantity_type = STOCK
    default_value = -1
    defined_for = StateCode.ND
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_105_25.htm",
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=36",
    )
    documentation = (
        "Months used before this month. Enter 12 or more after exhaustion. "
        "For a year, enter the months used before January. The model counts "
        "on from there. Enter single months if a month didn't count. If wages "
        "end before six months in a row were used, the count starts again, "
        "except after quitting without good cause. So enter 0 for the first "
        "month of the next wages, then 1 and so on. The "
        "months of a parent's spouse who isn't the child's parent change nothing. "
        "Omit or enter -1 to use the calendar month."
    )

    def set_input(holder, period, array):
        # A reported month neither changes later counts nor fills unknown ones.
        branch = get_input_branch(holder)
        array = np.asarray(array)
        for offset, month in enumerate(period.get_subperiods(MONTH)):
            count = where(array >= 0, array + offset, -1)
            reported = get_stored_input(holder, month, branch)
            if reported is not None:
                count = where(reported >= 0, reported, count)
            holder.set_input(month, count, branch)

    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)
