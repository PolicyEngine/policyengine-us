from policyengine_us.model_api import *


class NMCCAPPlacementType(Enum):
    NOT_STATED = "Not stated"
    PART_TIME = "Part-time care"
    WRAP_AROUND = "Wrap-around care"
    NO_PLACEMENT = "No paid care"


class nm_ccap_placement_type(Variable):
    value_type = Enum
    entity = Person
    possible_values = NMCCAPPlacementType
    default_value = NMCCAPPlacementType.NOT_STATED
    definition_period = MONTH
    label = "New Mexico CCAP placement type"
    defined_for = StateCode.NM
    documentation = (
        "The kind of care in the child's placement agreement. It decides the "
        "child's rate whatever the hours, and says nothing about brothers or "
        "sisters. Wrap-around care is care by one provider all year for a child "
        "in Head Start, New Mexico PreK or school. Part-time care is other care "
        "below 29 hours a week, or care by more than one provider. Enter no "
        "paid care for a child without a placement. Part-time and wrap-around "
        "count from December 2025, the first full month of the state's own "
        "rates for them."
    )
    reference = (
        "https://www.nmececd.org/wp-content/uploads/2025/11/8.9.3_integrated_FULL-TEXT.pdf#page=16",
        "https://prod-rf-lambda.rtssaas.com/PublicFiles/d89c47bd0d70402dba89b03a22bda6d1/b0e207a9-a1a3-412d-9660-0a6e925f6f25/8.9.3.pdf#page=18",
        "https://www.nmececd.org/wp-content/uploads/2026/01/Provider-Rate-Tables_January29_2026_ENG.pdf#page=1",
    )
