from policyengine_us.model_api import *


class self_employed_pension_elective_deferrals(Variable):
    value_type = float
    entity = Person
    label = "Self-employed plan elective deferrals"
    unit = USD
    default_value = -1
    documentation = (
        "The person's allowable elective deferrals to their own self-employed "
        "retirement plan for the tax year under section 402(g)(3), including "
        "designated Roth deferrals. Exclude employer contributions. Enter zero "
        "for employer contributions only. This total caps regular deferrals "
        "first and then age catch-ups across all businesses. Report its Roth "
        "share in self_employed_pension_roth_elective_deferrals. If omitted "
        "(-1), the deduction assumes unused deductible room and the saver's credit "
        "counts deductible contributions up to the unused workplace deferral "
        "limit. Other negative entries count as zero."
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
