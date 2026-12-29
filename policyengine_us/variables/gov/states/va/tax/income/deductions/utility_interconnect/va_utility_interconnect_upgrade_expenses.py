from policyengine_us.model_api import *


class va_utility_interconnect_upgrade_expenses(Variable):
    value_type = float
    entity = TaxUnit
    label = "Virginia utility interconnect qualifying upgrade expenses"
    documentation = (
        "Amount paid or cost incurred for installing a qualifying upgrade required "
        "to interconnect a triggering project, as defined in Va. Code § 56-596.5, "
        "excluding amounts deducted under Va. Code § 58.1-402."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-322.03/"
    )
