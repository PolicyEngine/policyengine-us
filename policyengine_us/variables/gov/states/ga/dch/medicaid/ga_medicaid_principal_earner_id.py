from policyengine_us.model_api import *


class ga_medicaid_principal_earner_id(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.GA
    label = "Person ID of the child's principal-earning parent for Georgia Medicaid"
    documentation = (
        "Report this on the child. The principal earner is the parent with "
        "higher earnings in the 24 months preceding application, or the parent "
        "designated when earnings are tied or cannot be established. Zero "
        "means the principal earner has not been identified."
    )
    reference = (
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/GA/GA-13-0020-MM1.pdf#page=17",
        "https://www.law.cornell.edu/cfr/text/45/233.100#a_3_vi_A",
    )
