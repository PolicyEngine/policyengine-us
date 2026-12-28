from policyengine_us.model_api import *


class WAECEAPCareArrangement(Enum):
    UNSPECIFIED = "Use reported foster care status"
    NONE = "No applicable care arrangement"
    UNRELATED_FOSTER_CARE = "Foster care with an unrelated caregiver"
    RELATED_FOSTER_CARE = "Foster care with a related caregiver"
    KINSHIP_CARE = "Kinship care with a relative"
    UNRELATED_KINSHIP_CARE = "Kinship care with a suitable unrelated caregiver"
    ADOPTED_FROM_CARE = "Adopted from foster or kinship care"


class wa_eceap_care_arrangement(Variable):
    value_type = Enum
    entity = Person
    possible_values = WAECEAPCareArrangement
    default_value = WAECEAPCareArrangement.UNSPECIFIED
    definition_period = MONTH
    defined_for = StateCode.WA
    label = "Care arrangement for a Washington ECEAP applicant"
    documentation = (
        "Select the care arrangement in the application month. If unspecified, "
        "a child flagged as currently in foster care is treated as an unrelated "
        "foster child for family size. Specify related foster care when the "
        "child would be included in another applicant's family under PAO-43(1). "
        "Kinship care may be with a relative or a suitable unrelated caregiver."
    )
    reference = (
        # PDF pages 49-50.
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2024-25-ECEAP-Performance-Standards.pdf#page=49",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
        # PDF pages 2 and 4.
        "https://www.dcyf.wa.gov/sites/default/files/forms/05-006.pdf#page=2",
    )
