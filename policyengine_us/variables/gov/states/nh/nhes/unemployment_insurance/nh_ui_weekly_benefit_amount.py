from policyengine_us.model_api import *


class nh_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "New Hampshire UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NH
    reference = (
        "https://gc.nh.gov/rsa/html/XXIII/282-A/282-A-25.htm",
        "https://mm.nh.gov/files/uploads/nhes/documents/nhes0177.pdf#page=1",
    )

    def formula(person, period, parameters):
        annual_earnings = max_(person("nh_ui_base_period_wages", period), 0)
        table = parameters(
            period
        ).gov.states.nh.nhes.unemployment_insurance.wba.schedule
        return table.calc(annual_earnings)
