from policyengine_us.model_api import *


class self_employed_pension_roth_elective_deferrals(Variable):
    value_type = float
    entity = Person
    label = "Designated Roth deferrals to self-employed plans"
    unit = USD
    documentation = (
        "Roth portion of self_employed_pension_elective_deferrals across all "
        "of the person's plans. Count only up to the reported nonnegative "
        "total. Zero or omission assumes pretax deferrals except for required "
        "Roth catch-ups. Roth deferrals use elective room but are excluded "
        "from the requested deduction."
    )
    definition_period = YEAR
    reference = (
        "https://www.irs.gov/pub/irs-prior/p560--2025.pdf#page=39",
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapD-partI-subpartA-sec402A.htm",
    )
