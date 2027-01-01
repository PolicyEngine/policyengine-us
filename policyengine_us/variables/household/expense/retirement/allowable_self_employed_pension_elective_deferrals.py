from policyengine_us.model_api import *


class allowable_self_employed_pension_elective_deferrals(Variable):
    value_type = float
    entity = Person
    label = "Allowable self-employed plan elective deferrals"
    unit = USD
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapD-partI-subpartA-sec402.htm"

    def formula(person, period, parameters):
        reported_deferrals = person("self_employed_pension_elective_deferrals", period)
        workplace = add(
            person,
            period,
            [
                "traditional_401k_contributions",
                "roth_401k_contributions",
                "traditional_403b_contributions",
                "roth_403b_contributions",
            ],
        )
        room = max_(person("elective_deferral_limit", period) - workplace, 0)
        contributions = person("self_employed_pension_contributions", period)
        return where(
            reported_deferrals == -1,
            min_(max_(contributions, 0), room),
            max_(reported_deferrals, 0),
        )
