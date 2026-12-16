from policyengine_us.model_api import *


class ny_medicaid_family_medically_needy_spend_down(Variable):
    value_type = float
    entity = Person
    label = "New York medically needy family monthly excess before medical bills or district payment"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-4.8",
        # PDF pages 1-2
        "https://healthweb-back.health.ny.gov/health_care/medicaid/publications/docs/gis/26ma05_att1.pdf#page=1",
    )

    def formula(person, period, parameters):
        income = person("ny_medicaid_family_medically_needy_income", period)
        limit = person("ny_medicaid_excess_income_income_limit", period)
        return max_(income - limit, 0)
