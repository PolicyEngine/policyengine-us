from policyengine_us.model_api import *


class hi_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Hawaii UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.HI
    reference = (
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0024.htm",
    )

    def formula(person, period, parameters):
        # HRS § 383-24: "The maximum potential benefits of an eligible
        # individual in a benefit year shall be twenty-six times the eligible
        # individual's weekly benefit amount."
        p = parameters(period).gov.states.hi.dlir.unemployment_insurance.mba
        weekly_benefit_amount = person("hi_ui_weekly_benefit_amount", period)
        # Candidate: us-hi:ui-benefit-duration
        return weekly_benefit_amount * p.wba_multiple
