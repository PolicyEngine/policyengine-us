from policyengine_us.model_api import *


class ok_faculty_preceptor_credit_carryover(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma faculty preceptor credit carried over into this tax year"
    documentation = (
        "Enter previously awarded credit that remains unused and available to "
        "carry forward under 68 O.S. 2357.409(D), excluding expired balances. "
        "The model does not track carryover across returns."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.oscn.net/applications/OCISWeb/DeliverDocument.asp?CiteID=495803",
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/tax-credits/511-CR.pdf#page=1",
    )
    defined_for = StateCode.OK
