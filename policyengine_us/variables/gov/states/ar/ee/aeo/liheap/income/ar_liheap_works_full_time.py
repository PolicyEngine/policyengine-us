from policyengine_us.model_api import *


class ar_liheap_works_full_time(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Works full time for Arkansas LIHEAP"
    documentation = (
        "Verified full-time employment under section 4.7. Average weekly "
        "hours alone do not establish this status."
    )
    defined_for = StateCode.AR
    reference = "https://liheapch.acf.gov/docs/2026/manuals/AR_Manual_2026.pdf#page=48"
