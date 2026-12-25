from policyengine_us.model_api import *


class ri_works_is_case_head(Variable):
    value_type = bool
    entity = Person
    label = "Heads a Rhode Island Works assistance case"
    documentation = (
        "Report a minor parent or pregnant minor who heads their own case, "
        "including within a household that contains another adult."
    )
    definition_period = MONTH
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE40/40-5.2/40-5.2-8.htm",
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13277_20250226153243922.pdf#page=123",
    )
    defined_for = StateCode.RI
