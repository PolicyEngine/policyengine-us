from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.marin.general_relief.eligibility.ca_marin_general_relief_earlier_months_of_aid import (
    _set_prior_aid,
)


class ca_ala_general_assistance_earlier_months_of_aid(Variable):
    value_type = int
    entity = Person
    label = "Earlier months counted toward the Alameda County General Assistance limit"
    definition_period = MONTH
    quantity_type = STOCK
    set_input = _set_prior_aid
    unit = "month"
    default_value = 0
    documentation = (
        "Enter full time-limited months before January still in the twelve months "
        "ending this month. A yearly 3 means last October through December. "
        "Enter 3 each month while at least three full months in another county "
        "or state still count (9-3-3.11). Do not include exempt months. "
        "Aid starts in the first eligible month, so April onward can show zero. "
        "For a June application enter zero ca_ala_general_assistance for January "
        "through May."
    )
    reference = (
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=16",
        "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=20",
    )
