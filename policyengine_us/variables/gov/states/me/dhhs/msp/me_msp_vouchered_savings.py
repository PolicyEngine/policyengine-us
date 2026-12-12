from policyengine_us.model_api import *


class me_msp_vouchered_savings(Variable):
    value_type = float
    entity = Person
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    defined_for = StateCode.ME
    label = "Maine MSP savings encumbered by voucher for a legal debt"
    documentation = """
    Portion of the person's liquid savings drawn by voucher for the express
    purpose of paying a legal debt. Included in the reported gross balances.
    """
    reference = "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/ME/ME-19-0001_0.pdf#page=22"

    def formula(person, period, parameters):
        # A voucher encumbers one month's balance; default to none so Core
        # does not carry a reported amount into later months.
        return 0
