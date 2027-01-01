from policyengine_us.model_api import *


class medicaid_ltss_initial_determination_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Internal marker for explicit initial eligibility determination inputs"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal marker populated by CountryTaxBenefitSystem.preprocess_situation "
        "when medicaid_ltss_is_initial_eligibility_determination is supplied "
        "sparsely or on an axis, preserving per-person prior-month carry-over "
        "and live set_input propagation for omitted people."
    )
