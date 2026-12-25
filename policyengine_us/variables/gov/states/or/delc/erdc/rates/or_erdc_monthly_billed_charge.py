from policyengine_us.model_api import *


class or_erdc_monthly_billed_charge(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    # Dividing a yearly entry by 12 would also divide the default that marks a
    # missing entry.
    set_input = None
    unit = USD
    label = "Oregon ERDC child care charge billed for the month"
    documentation = (
        "What the provider charges for the child's care in this month. Without "
        "an entry, a month's charge is one twelfth of the year's child care "
        "expenses. An entry for a year is each month's charge."
    )
    # A charge can't be negative, so -1 denotes missing input. Zero is a valid
    # charge.
    default_value = -1.0
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0050"
    )
