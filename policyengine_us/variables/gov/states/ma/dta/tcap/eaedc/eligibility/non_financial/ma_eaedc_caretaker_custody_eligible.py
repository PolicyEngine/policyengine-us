from policyengine_us.model_api import *


class ma_eaedc_caretaker_custody_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Dependent child's caretaker meets the EAEDC custody requirement"
    definition_period = MONTH
    # PDF pages 114–115
    reference = "https://www.mass.gov/doc/chapter-703-nonfinancial-eligibility-0/download#page=114"
    documentation = (
        "Set for a dependent child whose caretaker has legal custody or "
        "guardianship, has verified good cause, or is still within the "
        "allowed verification period."
    )
    defined_for = StateCode.MA
