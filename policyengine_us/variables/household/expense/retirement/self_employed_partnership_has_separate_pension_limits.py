from policyengine_us.model_api import *


class self_employed_partnership_has_separate_pension_limits(Variable):
    value_type = bool
    entity = Person
    label = "Partnership plan has separate section 415 limits"
    documentation = (
        "Whether the partnership plan and the person's own business plans "
        "are maintained separately by employers that are treated as separate "
        "under section 415. Applies when the retirement plan business is ALL. "
        "The default pools the plans when their affiliation is unknown."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/pdf/USCODE-2023-title26-subtitleA-chap1-subchapD-partI-subpartB-sec415.pdf",
        "https://www.ecfr.gov/current/title-26/section-1.415(a)-1",
    )
