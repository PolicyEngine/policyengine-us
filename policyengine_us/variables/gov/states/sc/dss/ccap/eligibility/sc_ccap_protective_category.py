from policyengine_us.model_api import *


class SCCCAPProtectiveCategory(Enum):
    NOT_ENTERED = "Category not entered"
    INCOME_TESTED = "Protective services with an income test"
    NO_INCOME_TEST = "Protective services without an income test"


class sc_ccap_protective_category(Variable):
    value_type = Enum
    possible_values = SCCCAPProtectiveCategory
    default_value = SCCCAPProtectiveCategory.NOT_ENTERED
    entity = SPMUnit
    definition_period = YEAR
    defined_for = StateCode.SC
    label = "South Carolina CCAP protective services income test category"
    documentation = (
        "Applies only when a member receives or needs protective services. "
        "INCOME_TESTED covers domestic violence, special needs and SNAP job "
        "training (October 2026 manual pp. 95, 97, 105). NO_INCOME_TEST "
        "covers an open protective treatment case, adoption from foster care, "
        "return to parents and kinship guardianship (October 2026 pp. 85, "
        "87, 90, 92, 93 and January 2025 pp. 81, 82, 86, 87, 88). "
        "NOT_ENTERED retains the continuing-family limit."
    )
    reference = (
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=81",
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=85",
    )
