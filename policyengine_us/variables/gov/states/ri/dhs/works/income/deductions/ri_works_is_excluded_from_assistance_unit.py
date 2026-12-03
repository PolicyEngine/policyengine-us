from policyengine_us.model_api import *


class ri_works_is_excluded_from_assistance_unit(Variable):
    value_type = bool
    entity = Person
    label = "Excluded from the Rhode Island Works assistance case"
    documentation = (
        "Report a household member outside the assistance case. The care "
        "deduction also excludes people reported or modeled to receive SSI "
        "and children reported to be in foster care."
    )
    definition_period = MONTH
    reference = "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13277_20250226153243922.pdf#page=32"
    defined_for = StateCode.RI
