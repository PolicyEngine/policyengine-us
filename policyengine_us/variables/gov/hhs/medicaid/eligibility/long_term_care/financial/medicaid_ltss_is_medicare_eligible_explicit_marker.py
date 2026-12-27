from policyengine_us.model_api import *


class medicaid_ltss_is_medicare_eligible_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Internal marker: annual is_medicare_eligible explicitly supplied"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Internal per-person boolean marker set by LTSS input preprocessing "
        "and post-build hooks when is_medicare_eligible is explicitly supplied "
        "for a person, so another person's annual Medicare override does not "
        "suppress disability-based Medicare entitlement in Rhode Island LTSS "
        "pathway screening."
    )
    reference = "https://rules.sos.ri.gov/regulations/part/210-50-00-6"
