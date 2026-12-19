from policyengine_us.model_api import *


class ar_medicaid_ltss_entry_month_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Internal marker for explicit Arkansas institutional entry month inputs"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal marker populated by CountryTaxBenefitSystem.preprocess_situation "
        "when ar_medicaid_ltss_is_month_of_institutional_entry is supplied sparsely "
        "or on an axis, preserving Core carry-forward of "
        "medicaid_ltss_is_initial_eligibility_determination for omitted people."
    )
