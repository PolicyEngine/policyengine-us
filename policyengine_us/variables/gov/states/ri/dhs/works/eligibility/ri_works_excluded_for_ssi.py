from policyengine_us.model_api import *


class ri_works_excluded_for_ssi(Variable):
    value_type = bool
    entity = Person
    label = "Excluded from Rhode Island Works for receiving SSI"
    definition_period = MONTH
    reference = (
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/5359.pdf#page=2",
        # PDF pages 113, 130
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13277_20250226153243922.pdf#page=113",
    )
    defined_for = StateCode.RI

    def formula_2008_10_01(person, period, parameters):
        return (person("ssi", period) > 0) | person("receives_ssi", period)
