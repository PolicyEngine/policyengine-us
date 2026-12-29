from policyengine_core.holders.helpers import (
    _drop_calculated_overlapping,
    _store_input,
    get_input_branch,
    get_stored_input,
)
from policyengine_us.model_api import *


def set_annual_hours(holder, period, array):
    # Stock dispatch normally carries a monthly override into later months.
    # Use the annual schedule for each worker’s unreported months instead.
    schedule = holder._to_array(array, validate_nan=True)
    branch = get_input_branch(holder)
    for month in period.get_subperiods(MONTH):
        reported = get_stored_input(holder, month, branch)
        hours = (
            schedule if reported is None else where(reported >= 0, reported, schedule)
        )
        _store_input(holder, month, hours, branch)
    _drop_calculated_overlapping(holder, period, branch)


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
        "the ongoing weekly schedule. A monthly entry applies only to that "
        "month. A yearly number gives the same hours for each unreported "
        "month. Enter the payer ID on the recipient when workers differ."
    )

    def formula(person, period, parameters):
        return np.full(person.count, -1.0)
