from policyengine_us.model_api import *


class ut_ui_maximum_benefit_amount(Variable):
    """Total benefit entitlement under Utah Code § 35A-4-401(4)(a).

    The weekly benefit amount "times the individual's potential duration". It
    caps the dollars paid in the benefit year, not the number of paid weeks.
    """

    value_type = float
    entity = Person
    label = "Utah UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ut_ui_monetarily_eligible"
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S401_1800010118000101.html",
    )

    def formula(person, period, parameters):
        return person("ut_ui_weekly_benefit_amount", period) * person(
            "ut_ui_max_weeks", period
        )
