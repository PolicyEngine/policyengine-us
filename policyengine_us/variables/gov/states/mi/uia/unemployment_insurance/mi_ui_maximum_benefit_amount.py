from policyengine_us.model_api import *


class mi_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Michigan UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    reference = "https://legislature.mi.gov/Laws/MCL?objectName=MCL-421-27"
    defined_for = StateCode.MI

    def formula_2026(person, period, parameters):
        # Under MCL 421.27(d) the cap is a number of weeks rather than
        # an independent dollar ceiling: multiply the rounded and clipped
        # number of weeks by the weekly benefit rate.
        weeks = person("mi_ui_max_weeks", period)
        wba = person("mi_ui_weekly_benefit_amount", period)
        return weeks * wba
