from policyengine_us.model_api import *


class la_medicaid_ltss_prior_csra_award(Variable):
    value_type = float
    entity = Person
    label = "Louisiana admission-year community spouse resource allowance"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional admission-year Community Spouse Resource Allowance (CSRA) "
        "established for a continuing Louisiana institutional case under "
        "LDH I-1660 (pp. 8, 10) and Chart Z-800 (for example, $157,920 for "
        "a December 2025 admission still within the transfer window during "
        "2026). When nonnegative on a continuing case, caps the Louisiana "
        "CSRA and continuing transfer-window allowance at the admission-year "
        "standard rather than re-indexing to the evaluation year's federal "
        "maximum. Defaults to -1 (not supplied, using the evaluation year's "
        "flat federal maximum)."
    )
    reference = (
        "https://ldh.la.gov/assets/medicaid/MedicaidEligibilityPolicy/I-1660.pdf#page=8",
        "https://ldh.la.gov/assets/medicaid/MedicaidEligibilityPolicy/Z-800.pdf#page=1",
    )
