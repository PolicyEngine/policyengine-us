from policyengine_us.model_api import *


class self_employed_pension_elective_deferrals(Variable):
    value_type = float
    entity = Person
    label = "Self-employed plan elective deferrals"
    unit = USD
    default_value = 0
    documentation = (
        "The person's allowable elective deferrals to their own self-employed "
        "retirement plan for the tax year under section 402(g)(3), including "
        "designated Roth deferrals. Negative amounts are ignored. Exclude "
        "nonelective and matching employer contributions. Report the elective "
        "share separately from the Schedule 1 line 16 deduction. This input "
        "defaults to zero when the split is unknown. Callers who supply only "
        "the deduction must also report eligible deferrals for them to count "
        "toward the saver's credit."
    )
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapD-partI-subpartA-sec402.htm",
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapD-partI-subpartA-sec402A.htm",
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleA-chap1-subchapD-partI-subpartA-sec408.htm",
        "https://www.irs.gov/pub/irs-prior/f8880--2025.pdf#page=2",
        "https://www.irs.gov/pub/irs-prior/p590a--2025.pdf#page=47",
        "https://www.irs.gov/pub/irs-prior/p560--2025.pdf#page=39",
    )
