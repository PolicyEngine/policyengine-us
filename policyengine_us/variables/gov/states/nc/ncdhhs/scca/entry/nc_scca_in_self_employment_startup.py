from policyengine_us.model_api import *


class nc_scca_in_self_employment_startup(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Has a documented NC SCCA self-employment startup allowance"
    documentation = "The agency has verified current self-employment and the recipient is within the applicable startup allowance."
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/FINAL-Chapter-7-Family-definition-and-determining-income-eligibility-08-05-24.pdf#page=27"
