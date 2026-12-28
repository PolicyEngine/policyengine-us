from policyengine_us.model_api import *


class nh_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "New Hampshire UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NH
    reference = (
        "https://gc.nh.gov/rsa/html/XXIII/282-A/282-A-25.htm",
        "https://mm.nh.gov/files/uploads/nhes/documents/nhes0188.pdf#page=15",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nh.nhes.unemployment_insurance.mba
        wba = person("nh_ui_weekly_benefit_amount", period)
        return wba * p.maximum_weeks
