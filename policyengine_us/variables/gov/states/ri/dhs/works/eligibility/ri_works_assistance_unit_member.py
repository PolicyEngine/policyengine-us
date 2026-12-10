from policyengine_us.model_api import *


class ri_works_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Rhode Island Works assistance unit member"
    definition_period = MONTH
    reference = (
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/5359.pdf#page=2",
        # PDF pages 32, 45, 129-130
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13277_20250226153243922.pdf#page=32",
    )
    defined_for = StateCode.RI

    def formula_2008_10_01(person, period, parameters):
        # Section 2.18.3(A) applies the assistance-unit rules in section 2.4,
        # which exclude people who do not meet the immigration requirements.
        immigration_eligible = person("is_citizen_or_legal_immigrant", period.this_year)
        excluded_for_ssi = person("ri_works_excluded_for_ssi", period)
        return immigration_eligible & ~excluded_for_ssi
