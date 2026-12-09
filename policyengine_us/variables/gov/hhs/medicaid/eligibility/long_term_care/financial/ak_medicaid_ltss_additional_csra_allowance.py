from policyengine_us.model_api import *


class ak_medicaid_ltss_additional_csra_allowance(Variable):
    value_type = float
    entity = Person
    label = "Alaska Medicaid LTSS additional authorized CSRA allowance"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Additional community spouse resource allowance ordered or "
        "authorized above the standard federal maximum under 7 AAC "
        "100.506(b) and (e) (for example, by administrative hearing "
        "decision or court order to generate additional income for the "
        "community spouse). Added to the standard federal-maximum CSRA "
        "when evaluating Alaska initial and continuing CSRA resource "
        "eligibility. Defaults to zero."
    )
    reference = "https://www.law.cornell.edu/regulations/alaska/7-AAC-100.506"
