from policyengine_us.model_api import *


class monthly_unemployment_compensation(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    # Keep the yearly missing value from being divided by twelve.
    quantity_type = STOCK
    default_value = -1
    label = "Unemployment compensation received in the month"
    documentation = (
        "SNAP, SSI, Pennsylvania's cash aid and Missouri Supplemental Nursing "
        "Care use this entry. "
        "Enter all twelve months, with zero "
        "for a month without this pay. An incomplete year counts as missing "
        "(-1). Enter the year's total in unemployment_compensation too, "
        "because taxes and every other program use that amount. If you have "
        "both wages and unemployment pay, enter both by month. Leave this blank "
        "for steady pay or if the state averages income (7 CFR 273.10(c)(3))."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(2)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(3)",
    )
