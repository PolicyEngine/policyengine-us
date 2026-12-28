from policyengine_us.model_api import *


class mt_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Montana UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "mt_ui_monetarily_eligible"
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0390/chapter_0510/part_0220/section_0040/0390-0510-0220-0040.html",
    )

    def formula(person, period, parameters):
        # MCA 39-51-2204: total benefits in the benefit year equal the weekly
        # benefit amount times the full weeks of benefit entitlement.
        weekly_benefit_amount = person("mt_ui_weekly_benefit_amount", period)
        max_weeks = person("mt_ui_max_weeks", period)
        return weekly_benefit_amount * max_weeks
