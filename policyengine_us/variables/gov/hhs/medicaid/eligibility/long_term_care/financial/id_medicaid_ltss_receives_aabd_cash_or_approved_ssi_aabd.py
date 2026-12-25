from policyengine_us.model_api import *


class id_medicaid_ltss_receives_aabd_cash_or_approved_ssi_aabd(Variable):
    value_type = bool
    entity = Person
    label = "Idaho spouse receives AABD cash or has approved SSI/AABD application"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicator that an Idaho spouse receives AABD cash assistance or has "
        "a filed and approved SSI or AABD cash application in the month. "
        "Under IDAPA 16.03.05.762, for a non-FSI married couple (no "
        "community spouse), the SSI method is mandatory—and community-"
        "property (CP) budgeting is precluded—whenever either spouse "
        "receives SSI, receives AABD cash, or has a filed and approved SSI "
        "or AABD application. Also triggered automatically when "
        "medicaid_ltss_ssi_income > 0, receives_ssi is True, or id_aabd > 0 "
        "is explicitly supplied. Defaults to False."
    )
    reference = "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=56"

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return False
