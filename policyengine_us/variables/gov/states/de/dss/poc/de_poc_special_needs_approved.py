from policyengine_us.model_api import *


class de_poc_special_needs_approved(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Whether Delaware DSS has approved special-needs child care for the child's own special need"
    defined_for = StateCode.DE
    reference = (
        "https://dhss.delaware.gov/dss/division-of-social-services/child-care-assistance/",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/dss/pdf/PurchaseofCareProviderHandbook_FINAL1_25_2023.pdf#page=79",
    )
