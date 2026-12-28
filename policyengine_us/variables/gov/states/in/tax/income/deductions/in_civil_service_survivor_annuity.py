from policyengine_us.model_api import *


class in_civil_service_survivor_annuity(Variable):
    value_type = float
    entity = Person
    label = "Indiana taxable federal civil service survivor annuity"
    unit = USD
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.taxable_pension_income"
    default_value = -1
    documentation = (
        "Part of taxable federal pension income received as the annuitant's "
        "surviving spouse. Enter zero for an entirely own pension. If omitted "
        "(-1), the whole pension of a surviving spouse is presumed inherited."
    )
    reference = "https://iga.in.gov/laws/2026/ic/titles/6#6-3-2-3.7"
