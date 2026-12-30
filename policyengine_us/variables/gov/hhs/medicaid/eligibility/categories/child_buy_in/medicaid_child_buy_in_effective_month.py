from policyengine_us.model_api import *


class medicaid_child_buy_in_effective_month(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Effective month of an approved child Medicaid buy-in or renewal"
    documentation = (
        "Report the month number in the year coverage begins, including for a "
        "prior-year award. Use the start of regular coverage, excluding "
        "retroactive months. Defaults to the reported approval month. Zero "
        "means no known start. A favorable monthly screen alone is not an award."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.926",
        # PDF pages 6-8
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho25001.pdf#page=6",
    )

    def formula(person, period, parameters):
        return person("medicaid_child_buy_in_determination_month", period)
