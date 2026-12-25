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
        "allowed verification period. New applicants should enter true "
        "during the first six months. Defaults to false. Without this input "
        "an unrelated caretaker's family gets no EAEDC as a caretaker family."
    )
    defined_for = StateCode.MA
