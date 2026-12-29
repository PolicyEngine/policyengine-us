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
        "An annual count applies separately to each month. Report changing "
        "counts monthly. Omit or enter -1 to use the calendar month."
    )

    def set_input(holder, period, array):
        # A reported month neither changes later counts nor fills unknown ones.
        branch = get_input_branch(holder)
        for month in period.get_subperiods(MONTH):
            reported = get_stored_input(holder, month, branch)
            count = array if reported is None else where(reported >= 0, reported, array)
            holder.set_input(month, count, branch)

    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)
