from policyengine_us.model_api import *


class ut_other_additions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Utah other additions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.UT
    documentation = (
        "Enter other Utah Code 59-10-114 additions as a positive amount. "
        "Report equitable adjustments separately in ut_equitable_adjustment."
    )
    reference = "https://le.utah.gov/xcode/Title59/Chapter10/59-10-S114.html"
