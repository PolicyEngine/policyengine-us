from policyengine_us.model_api import *


class medicaid_ltss_medicare_enrolled_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Internal marker: annual medicare_enrolled explicitly supplied"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Internal per-person boolean marker set by LTSS input preprocessing "
        "and post-build hooks when medicare_enrolled is explicitly supplied "
        "for a person, so another person's annual Medicare enrollment override "
        "does not mask per-person eligibility in Rhode Island LTSS pathway "
        "screening."
    )
    reference = "https://rules.sos.ri.gov/regulations/part/210-50-00-6"
