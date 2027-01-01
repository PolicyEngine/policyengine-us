from policyengine_us.model_api import *


class la_ccap_minimum_wage_weekly_hours(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    quantity_type = STOCK
    label = "Louisiana CCAP weekly work hours at or above the federal minimum wage"
    unit = "hour"
    documentation = (
        "Average weekly hours of employment and self-employment paid at or above "
        "the federal minimum wage for the month's activity assessment. Enter zero "
        "if no hours qualify. Enter the hours when one job or business pays less "
        "than the minimum wage, such as a farm that loses money, beside another "
        "that pays enough: annual totals do not say which hours were paid. Leave "
        "unset to estimate qualifying hours from annual earnings, weeks worked, "
        "and usual weekly hours. With less than twice the required hours in all, "
        "the estimate takes a business loss off other business earnings, and a "
        "person in the home who is outside the household counts too."
    )
    default_value = -1
    defined_for = StateCode.LA
    reference = "https://doe.louisiana.gov/docs/default-source/academics/bulletin-139.pdf?Status=Master&sfvrsn=f94813df_2#page=22"

    def formula(person, period, parameters):
        # An unreported month uses the annual estimate, even when a prior
        # month had verified hours.
        return person.filled_array(-1)
