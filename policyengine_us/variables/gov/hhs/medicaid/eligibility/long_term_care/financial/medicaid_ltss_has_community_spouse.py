from policyengine_us.model_api import *


class medicaid_ltss_has_community_spouse(Variable):
    value_type = bool
    entity = Person
    label = "Has a community spouse for Medicaid LTSS"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Explicit indication that the LTSS applicant has a community spouse "
        "for spousal-impoverishment protections. It is not inferred from a "
        "tax, household, or marital unit."
    )
    reference = "https://uscode.house.gov/us/usc/t42/s1396r-5/"
