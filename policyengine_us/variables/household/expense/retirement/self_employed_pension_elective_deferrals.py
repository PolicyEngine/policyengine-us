from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.retirement.self_employed_pension_contribution_limit import (
    elective_deferral_room,
)


class self_employed_pension_elective_deferrals(Variable):
    value_type = float
    entity = Person
    label = "Self-employed plan elective deferrals"
    documentation = (
        "Elective deferrals included in the person's self-employed pension "
        "contributions. When the amount is unspecified, the model treats "
        "contributions as elective deferrals up to the person's remaining "
        "deferral and catch-up room. Any excess is an employer contribution."
    )
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapD-partI-subpartA-sec402.htm",
        "https://www.irs.gov/pub/irs-prior/f8880--2025.pdf#page=2",
    )

    def formula(person, period):
        contributions = person("self_employed_pension_contributions", period)
        return min_(max_(0, contributions), elective_deferral_room(person, period))
