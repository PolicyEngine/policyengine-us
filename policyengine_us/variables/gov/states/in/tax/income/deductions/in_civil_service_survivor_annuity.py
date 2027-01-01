from policyengine_us.model_api import *


class in_civil_service_survivor_annuity(Variable):
    value_type = float
    entity = Person
    label = "Indiana taxable federal civil service survivor annuity"
    unit = USD
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.taxable_pension_income_per_capita"
    default_value = -1
    documentation = (
        "Part of taxable federal pension income received as the annuitant's "
        "surviving spouse. Enter the inherited part for each widowed person on "
        "the return, using zero for a pension entirely their own. Use the same "
        "year as the pension because earlier entries grow with pensions. If "
        "omitted, a surviving spouse’s whole pension is presumed inherited."
    )
    reference = "https://iga.in.gov/laws/2026/ic/titles/6#6-3-2-3.7"
