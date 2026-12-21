from policyengine_us.model_api import *


class or_schedule_1a_subtraction_overlap(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oregon Schedule 1-A subtractions included in other subtractions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OR
    documentation = (
        "Enter the part of or_other_subtractions also claimed as a modeled "
        "Oregon Schedule 1-A subtraction. Use this for saved inputs that "
        "already include amounts for codes 390, 391 or 392. Both amounts "
        "reduce Oregon AGI until you identify the overlap with this input. "
        "Because PolicyEngine carries forward and uprates USD inputs across "
        "years alongside or_other_subtractions, explicitly set this input to "
        "0 in any later year when a prior-year overlap no longer applies."
    )
    reference = "https://www.oregon.gov/dor/forms/FormsPubs/publication-or-17_101-431_2025.pdf#page=70"
