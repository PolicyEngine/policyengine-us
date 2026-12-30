from policyengine_us.model_api import *


class ar_liheap_emancipated_applicant(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Emancipated applicant heading an Arkansas LIHEAP household"
    documentation = (
        "The person is emancipated and applies as the head of household "
        "under section 4.7. Tax filing roles do not establish either fact."
    )
    defined_for = StateCode.AR
    reference = "https://liheapch.acf.gov/docs/2026/manuals/AR_Manual_2026.pdf#page=48"
