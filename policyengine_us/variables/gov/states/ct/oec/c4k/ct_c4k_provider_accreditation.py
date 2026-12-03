from policyengine_us.model_api import *


class CTC4KProviderAccreditation(Enum):
    UNSPECIFIED = "Unspecified"
    NONE = "No accreditation"
    NAEYC_RECOGNITION = "NAEYC Recognition"
    NAEYC = "NAEYC Accreditation"
    NAEYC_PLUS = "NAEYC Accreditation+"
    COA = "Council on Accreditation"
    NEASC = "New England Association of Schools and Colleges"
    NAFCC = "National Association for Family Child Care"


class ct_c4k_provider_accreditation(Variable):
    value_type = Enum
    possible_values = CTC4KProviderAccreditation
    default_value = CTC4KProviderAccreditation.UNSPECIFIED
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.CT
    label = "Accrediting body and tier of the child's Care 4 Kids provider"
    reference = (
        "https://www.ctcare4kids.com/provider-information/payment-rates/#payment-incentives",
        "https://www.ctoec.org/forms-documents/naeyc-accreditation-and-transmittal-12-2025.pdf#page=1",
    )
