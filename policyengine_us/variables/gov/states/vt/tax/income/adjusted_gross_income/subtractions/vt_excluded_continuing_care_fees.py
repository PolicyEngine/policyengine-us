from policyengine_us.model_api import *


class vt_excluded_continuing_care_fees(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Continuing-care fees excluded from the Vermont medical deduction"
    unit = USD
    default_value = 0
    min_value = 0
    defined_for = StateCode.VT
    reference = "https://legislature.vermont.gov/statutes/section/32/151/05811"
    documentation = (
        "Under 32 V.S.A. § 5811(21)(C)(iv)(II), enter only the portion of "
        "the federal Schedule A line 4 deduction attributable to continuing-care "
        "entrance fees or recurring monthly payments above the applicable federal "
        "long-term care insurance premium limit. Only fees to a "
        "continuing-care community that Vermont regulates under 8 V.S.A. "
        "chapter 151 count. Enter zero for payments within the limit. An amount "
        "entered for one year carries into later years of the calculation, so enter "
        "each later year's own amount, or zero."
    )
