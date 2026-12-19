from policyengine_us.model_api import *


class wa_cash_assistance_care_expense_verified(Variable):
    value_type = bool
    entity = Person
    label = "Washington cash assistance care expenses are verified"
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-450-0170&pdf=true#page=1"
    )
    documentation = (
        "Whether the pre-approval care payments entered for this recipient "
        "were verified."
    )
