from policyengine_us.model_api import *


class csrs_retirement_pay(Variable):
    value_type = float
    entity = Person
    label = "Civil Service Retirement System (CSRS) retirement income"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Retirement income from the federal Civil Service Retirement System. "
        "Include the same pension in taxable_public_pension_income, and any "
        "tax-free part in tax_exempt_public_pension_income: federal income tax "
        "reads it only there."
    )
    reference = "https://tax.vermont.gov/individuals/seniors-and-retirees"  # Exemption for Civil Service Retirement System (CSRS)
    uprating = "calibration.gov.irs.soi.taxable_pension_income"
