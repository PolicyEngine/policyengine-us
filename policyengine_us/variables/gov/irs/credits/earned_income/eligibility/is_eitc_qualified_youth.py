from policyengine_us.model_api import *


class is_eitc_qualified_youth(Variable):
    value_type = bool
    entity = Person
    label = (
        "Qualified former foster youth or qualified homeless youth for the 2021 EITC"
    )
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-117publ2/pdf/PLAW-117publ2.pdf#page=151",
        "https://www.irs.gov/pub/irs-prior/f1040--2021.pdf",
    )
    documentation = (
        "Whether the person meets the 2021 EITC former foster youth "
        "or homeless youth definition and the associated consent or "
        "certification requirements of IRC section 32(n)(1)(D) or (E). "
        "Corresponds to Form 1040 line 27a's qualified youth checkbox."
    )
