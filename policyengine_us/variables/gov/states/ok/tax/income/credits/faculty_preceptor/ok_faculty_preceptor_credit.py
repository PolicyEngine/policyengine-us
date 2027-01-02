from policyengine_us.model_api import *


class ok_faculty_preceptor_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma faculty preceptor credit available"
    documentation = (
        "The available credit on Form 511-CR line 16, before the limitation "
        "based on tax liability. Eligibility and award amounts are determined "
        "by the Oklahoma Health Care Workforce Training Commission."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.oscn.net/applications/OCISWeb/DeliverDocument.asp?CiteID=495803",
        # PDF pages 1, 5
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/tax-credits/511-CR.pdf#page=1",
    )
    defined_for = StateCode.OK
    adds = "gov.states.ok.tax.income.credits.faculty_preceptor.components"
