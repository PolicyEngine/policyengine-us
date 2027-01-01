from policyengine_us.model_api import *


class mo_tanf_expected_to_complete_secondary_school_before_19(Variable):
    value_type = bool
    entity = Person
    default_value = True
    label = "Expected to complete secondary school before age 19 for Missouri TANF"
    documentation = (
        "Whether an 18-year-old secondary student is reasonably expected "
        "to finish before turning 19. True when unknown."
    )
    definition_period = YEAR
    reference = "https://revisor.mo.gov/main/OneSection.aspx?section=208.040"
    defined_for = StateCode.MO
