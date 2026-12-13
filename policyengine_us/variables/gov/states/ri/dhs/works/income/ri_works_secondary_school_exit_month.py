from policyengine_us.model_api import *


class ri_works_secondary_school_exit_month(Variable):
    value_type = int
    entity = Person
    label = "Month a student left full-time secondary school or equivalent training"
    documentation = (
        "For Rhode Island Works, enter 1 through 12 for the month the "
        "student completed or discontinued full-time secondary school or "
        "equivalent training. Zero indicates no exit month was reported "
        "for the year."
    )
    definition_period = YEAR
    # PDF pages 37-39
    reference = "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13277_20250226153243922.pdf#page=37"
    defined_for = StateCode.RI

    def formula(person, period, parameters):
        return person.filled_array(0)
