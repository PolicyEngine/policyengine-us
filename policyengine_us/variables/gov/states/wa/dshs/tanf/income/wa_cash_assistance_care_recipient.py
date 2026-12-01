from policyengine_us.model_api import *


class wa_cash_assistance_care_recipient(Variable):
    value_type = bool
    entity = Person
    label = "Included recipient of Washington cash assistance care"
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-408-0015&pdf=true#page=1"
    )
    documentation = (
        "Whether this person would receive TANF, SFA, or RCA with the applicant "
        "if the assistance unit meets the financial tests. Supply membership "
        "in the assistance unit, which may differ from SPM unit membership."
    )
