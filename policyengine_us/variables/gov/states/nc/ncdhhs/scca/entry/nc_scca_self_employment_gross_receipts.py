from policyengine_us.model_api import *


class nc_scca_self_employment_gross_receipts(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Monthly gross self-employment receipts for NC SCCA"
    documentation = "Gross receipts before deductions used for this month's gainful-employment determination. The default leaves receipts unspecified and uses annual income as a proxy."
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/FINAL-Chapter-7-Family-definition-and-determining-income-eligibility-08-05-24.pdf#page=21"
    unit = USD
    default_value = -1
