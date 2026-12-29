from policyengine_us.model_api import *


class nc_scca_self_employment_gross_receipts(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Monthly gross self-employment receipts for NC SCCA"
    documentation = "Gross receipts before deductions used in the agency's gainful-employment determination, averaged over its assessment period when earnings vary seasonally. Use the seasonal variation input if reporting zero receipts for an ordinary low month that leaves the existing determination in effect. If unspecified, any annual net income from self-employment other than zero counts as work, a loss included."
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/FINAL-Chapter-7-Family-definition-and-determining-income-eligibility-08-05-24.pdf#page=21"
    unit = USD
    default_value = -1
