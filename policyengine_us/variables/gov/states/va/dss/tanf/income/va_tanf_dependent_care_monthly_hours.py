from policyengine_core.holders.helpers import get_input_branch, get_stored_input
from policyengine_us.model_api import *


def set_annual_hours(holder, period, array):
    # Stock dispatch normally carries a monthly override into later months.
    # Use the annual schedule for each worker’s unreported months instead.
    branch = get_input_branch(holder)
    for month in period.get_subperiods(MONTH):
        # Core groups workers by their reported periods. An explicit -1
        # selects weekly hours and must survive the annual default.
        if get_stored_input(holder, month, branch) is None:
            holder.set_input(month, array, branch)


class va_tanf_dependent_care_monthly_hours(Variable):
    value_type = float
    entity = Person
    label = "Actual or expected hours worked for Virginia TANF dependent care"
    unit = "hour"
    definition_period = MONTH
    default_value = -1
    quantity_type = STOCK
    set_input = set_annual_hours
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=54"
    documentation = (
        "Use for on-call or fluctuating work or when employment begins or ends "
        "in the budget month. Enter zero for a month off. A blank or -1 uses "
        "the ongoing weekly schedule. If weekly hours are missing for a "
        "worker with earnings, the yearly entry sets the limit instead. "
        "A monthly entry applies only to that "
        "month. A yearly number gives the same hours for each unreported "
        "month. Enter the payer ID on the recipient when workers differ."
    )

    def formula(person, period, parameters):
        return np.full(person.count, -1.0)
