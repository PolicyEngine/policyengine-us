from policyengine_us.model_api import *


class wa_cash_assistance_care_paid_before_approval(Variable):
    value_type = float
    entity = Person
    label = "Washington care expenses paid before cash assistance approval"
    definition_period = MONTH
    unit = USD
    reference = (
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-450-0170&pdf=true#page=1"
    )
    documentation = (
        "Net out-of-pocket payments for this recipient in the benefit month "
        "before TANF, SFA, or RCA approval. Enter the amount before proration. "
        "For mixed bills, total the verified payments to eligible providers "
        "and set the verification and provider eligibility inputs for that subtotal."
    )
