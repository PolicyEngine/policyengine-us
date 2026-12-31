from policyengine_us.model_api import *


class md_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Maryland UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "md_ui_monetarily_eligible"
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gle&section=8-808",
    )

    def formula(person, period, parameters):
        # § 8-808(c) caps base benefits and pays dependents' allowances separately.
        p = parameters(period).gov.states.md.labor.unemployment_insurance.mba
        weekly_benefit_amount = person("md_ui_weekly_benefit_amount", period)
        return weekly_benefit_amount * p.max_weeks
