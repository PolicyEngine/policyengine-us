from policyengine_us.model_api import *


class mi_fip_reported_qualifying_school_attendance(Variable):
    value_type = bool
    entity = Person
    label = "Reported to attend a qualifying school in the month for the Michigan FIP student earnings exclusion"
    documentation = (
        "Enter this for attendance that is_in_k12_school misses, such as GED "
        "classes, a school break with plans to return, and the month that "
        "attendance ends. "
        "An entry carries forward to later months until another replaces it."
    )
    definition_period = MONTH
    defined_for = StateCode.MI
    # PDF pages 2-3
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/501.pdf#page=2"
    )
