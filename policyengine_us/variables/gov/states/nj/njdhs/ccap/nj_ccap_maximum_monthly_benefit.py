from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.ccap.nj_ccap_maximum_weekly_benefit import (
    nj_ccap_provider_rate,
)


class nj_ccap_maximum_monthly_benefit(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "New Jersey CCAP maximum monthly benefit per child"
    definition_period = MONTH
    defined_for = "nj_ccap_eligible_child"
    reference = (
        # PDF pages 1-4
        "https://www.childcarenj.gov/ChildCareNJ/media/media_library/Max_CC_Payment_Rates.pdf#page=1",
        # PDF pages 1-4
        "https://bergencountynj.gov/wp-content/uploads/2025/03/CC-230-March-2025-Rate-Chart.pdf#page=1",
    )

    def formula(person, period, parameters):
        weekly = person("nj_ccap_maximum_weekly_benefit", period)
        return weekly * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)

    def formula_2025_03_01(person, period, parameters):
        # The chart prints monthly rates next to the weekly ones. They are a
        # little lower than 52/12 of the weekly rates.
        rates = parameters(period).gov.states.nj.njdhs.ccap.rates.monthly
        return nj_ccap_provider_rate(person, period, rates)
