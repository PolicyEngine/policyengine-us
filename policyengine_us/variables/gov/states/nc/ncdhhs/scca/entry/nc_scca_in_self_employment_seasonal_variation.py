from policyengine_us.model_api import *


class nc_scca_in_self_employment_seasonal_variation(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Has an ordinary seasonal reduction in NC SCCA self-employment receipts"
    documentation = "The agency has kept the existing self-employment determination for this certified month because lower receipts reflect a normal seasonal variation in the ongoing business."
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/FINAL-Chapter-7-Family-definition-and-determining-income-eligibility-08-05-24.pdf#page=21"
