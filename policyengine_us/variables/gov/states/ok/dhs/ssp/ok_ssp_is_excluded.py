from policyengine_us.model_api import *


class ok_ssp_is_excluded(Variable):
    value_type = bool
    entity = Person
    label = "Oklahoma SSP exclusion applies"
    definition_period = MONTH
    reference = "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-15-1-5"
    documentation = (
        "Public facility, psychiatric stay over 30 days, prohibited resource "
        "transfer, unmet benefit pursuit, or state-paid out-of-home child "
        "placement under 340:15-1-5(b), or inclusion in a TANF benefit under "
        "340:15-1-5(d). For a spouse in a TANF benefit, also set "
        "ssi_receives_public_income_maintenance. For a spouse who lives away "
        "in a facility, also set ssi_lives_in_medical_treatment_facility or "
        "is_incarcerated; otherwise the excluded spouse is treated as an "
        "ineligible spouse living in the household."
    )
