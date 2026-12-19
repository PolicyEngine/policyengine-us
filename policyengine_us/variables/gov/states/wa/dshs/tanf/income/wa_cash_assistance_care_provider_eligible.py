from policyengine_us.model_api import *


class wa_cash_assistance_care_provider_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Provider is eligible for the Washington cash assistance care deduction"
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-450-0170&pdf=true#page=1"
    )
    documentation = (
        "Whether the pre-approval payments entered were for care by an "
        "eligible provider. The current rule excludes a parent or stepparent "
        "of the care recipient."
    )
