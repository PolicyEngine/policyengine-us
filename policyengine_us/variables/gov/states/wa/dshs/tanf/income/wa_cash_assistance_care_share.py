from policyengine_us.model_api import *


class wa_cash_assistance_care_share(Variable):
    value_type = float
    entity = SPMUnit
    label = "Eligible share of the Washington cash assistance approval month"
    definition_period = MONTH
    unit = "/1"
    reference = (
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-406-0055&pdf=true#page=1"
    )
    documentation = (
        "Share of the month eligible for benefits, based on the eligibility "
        "date for the TANF, SFA, or RCA application. Enter zero for months "
        "after approval and one for a full eligible approval month."
    )
