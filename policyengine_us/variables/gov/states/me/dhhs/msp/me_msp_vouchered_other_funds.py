from policyengine_us.model_api import *


class me_msp_vouchered_other_funds(Variable):
    value_type = float
    entity = Person
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    defined_for = StateCode.ME
    label = "Other Maine MSP funds encumbered by voucher for a legal debt"
    documentation = """
    Portion of the person's liquid resources outside qualifying savings drawn
    by voucher for the express purpose of paying a legal debt. Included in the
    reported gross balances.
    """
    reference = "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/ME/ME-19-0001_0.pdf#page=22"
