from policyengine_us.model_api import *


class ut_subtractions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Utah subtractions"
    unit = USD
    documentation = (
        "Utah Code 59-10-114 subtractions excluding equitable adjustments "
        "and the separately calculated state tax refund."
    )
    definition_period = YEAR
    defined_for = StateCode.UT
    reference = "https://le.utah.gov/xcode/Title59/Chapter10/59-10-S114.html?v=C59-10-S114_2022032320220323"

    adds = ["us_govt_interest", "ut_other_subtractions"]
