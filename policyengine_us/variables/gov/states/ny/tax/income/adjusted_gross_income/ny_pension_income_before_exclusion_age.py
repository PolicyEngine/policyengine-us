from policyengine_us.model_api import *


class ny_pension_income_before_exclusion_age(Variable):
    value_type = float
    entity = Person
    label = "New York pension income received before reaching age 59½"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NY
    documentation = (
        "Include otherwise qualifying payments received before the day you "
        "reached age 59½ in the year you reached that age. "
        "This amount counts only for the year you enter it for. "
        "Enter only amounts included in your pension, annuity or retirement "
        "income for New York IT-201 line 29. Omit public pensions on line 26, "
        "and omit payments that you inherited, because the age of the person "
        "who earned them counts there, not yours. "
        "Report each amount in only one of the two line 29 adjustments."
    )
    reference = (
        "https://www.tax.ny.gov/forms/html-instructions/2025/it/it201i-2025.htm#line-29"
    )
