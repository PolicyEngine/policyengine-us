from policyengine_us.model_api import *


class permanent_disability_retirement_pay_weeks(Variable):
    value_type = float
    entity = Person
    label = "weeks of permanent disability retirement pay"
    unit = "week"
    documentation = (
        "Number of weeks of the year for which the person received "
        "permanent_disability_retirement_pay. Defaults to the whole year; "
        "enter fewer weeks if the pay started or stopped during the year. "
        "Used where a state limits disability pay to an amount per week."
    )
    definition_period = YEAR
    default_value = WEEKS_IN_YEAR
    reference = "https://forms.in.gov/Download.aspx?id=17334#page=2"
