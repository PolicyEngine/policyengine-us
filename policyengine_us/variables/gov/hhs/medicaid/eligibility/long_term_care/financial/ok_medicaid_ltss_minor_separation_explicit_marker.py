from policyengine_us.model_api import *


class ok_medicaid_ltss_minor_separation_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Internal marker for explicit Oklahoma minor separation month inputs"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal marker populated by CountryTaxBenefitSystem.preprocess_situation "
        "when ok_medicaid_ltss_is_month_of_separation_from_parents is supplied "
        "sparsely or on an axis, preserving per-person fallback to "
        "medicaid_ltss_is_initial_eligibility_determination for omitted people."
    )
