from policyengine_us.model_api import *


class or_tanf_excluded_from_financial_group(Variable):
    value_type = bool
    entity = Person
    label = "Excluded from the Oregon TANF financial group"
    definition_period = MONTH
    reference = (
        "https://ch461rules.odhs.oregon.gov/rules/461-110-0530.pdf#page=3",
        # PDF pages 14-15
        "https://ch461rules.odhs.oregon.gov/historical/461-110-0530_history.pdf#page=14",
    )

    def formula(person, period, parameters):
        return (
            (person("ssi", period) > 0)
            | person("receives_ssi", period)
            | person("or_tanf_excluded_caretaker", period)
        )
