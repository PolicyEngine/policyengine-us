from policyengine_us.model_api import *


class allowable_self_employed_pension_elective_deferrals(Variable):
    value_type = float
    entity = Person
    label = "Allowable reported self-employed plan elective deferrals"
    unit = USD
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapD-partI-subpartA-sec402.htm"

    def formula(person, period, parameters):
        reported_deferrals = person("self_employed_pension_elective_deferrals", period)
        return max_(reported_deferrals, 0)
