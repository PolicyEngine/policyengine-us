from policyengine_us.model_api import *


class nc_scca_is_responsible_adult(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Responsible for a child in the NC SCCA case"
    documentation = "Set for a primary caretaker whose relationship is missing from the parent links, such as a custodial grandparent. The model associates the caretaker with children in their tax unit or, if there are no eligible children in that tax unit, with children in their SPM unit."
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/FINAL-Chapter-7-Family-definition-and-determining-income-eligibility-08-05-24.pdf#page=5"
