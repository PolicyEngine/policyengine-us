from policyengine_us.model_api import *


class ca_cdcc_paid_over_half_household_costs(Variable):
    value_type = bool
    entity = TaxUnit
    label = (
        "California care credit filer paid over half the cost of keeping up the home"
    )
    definition_period = YEAR
    defined_for = StateCode.CA
    default_value = True
    documentation = (
        "For the separate-return exception, enter false if the filer paid "
        "half or less of the cost of maintaining the household. Without an "
        "entry, retain the assumption that the filer maintained the home."
    )
    reference = (
        "https://www.ftb.ca.gov/forms/2025/2025-3506-instructions.html",
        "https://uscode.house.gov/us/usc/t26/s21/#e-4",
    )
