from policyengine_us.model_api import *


class va_qualified_national_guard_pay(Variable):
    value_type = float
    entity = Person
    label = "Virginia qualifying National Guard pay"
    documentation = (
        "Wages or salaries for up to 39 calendar days of active or inactive "
        "service in the Virginia National Guard. Enter zero for ranks above "
        "O3 before 2023 or above O6 beginning in 2023. Include this pay in "
        "wages for federal AGI. The dollar cap is applied separately."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-322.02/"
    )
