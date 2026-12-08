from policyengine_us.model_api import *


class medicaid_ltss_csra_explicit_input_marker(Variable):
    value_type = bool
    entity = Person
    label = "Internal marker for explicit per-person medicaid_ltss_csra inputs"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal marker populated by CountryTaxBenefitSystem.preprocess_situation "
        "when a situation supplies medicaid_ltss_csra sparsely for a subset of "
        "people or along an axis, so omitted households retain their statutory "
        "CSRA calculation while explicit $0 (including -0.0) inputs are honored."
    )
