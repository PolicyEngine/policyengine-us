from policyengine_us.model_api import *


class monthly_employment_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    # Keep the yearly missing value from being divided by twelve.
    quantity_type = STOCK
    default_value = -1
    label = "Wages received in the month"
    documentation = (
        "SNAP, SSI, Minnesota Supplemental Aid and Missouri's Supplemental "
        "Nursing Care use this entry. "
        "Enter all twelve months, with zero "
        "for a month without this pay. An incomplete year counts as missing "
        "(-1). Enter the year's total in employment_income too, "
        "because taxes and the other programs use that amount. If you have "
        "both wages and unemployment pay, enter both by month. Leave this blank "
        "for steady pay or if the state averages income (7 CFR 273.10(c)(3))."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(2)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(3)",
    )
