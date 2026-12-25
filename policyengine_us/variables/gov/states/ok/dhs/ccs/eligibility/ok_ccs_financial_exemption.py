from policyengine_us.model_api import *


class OKCCSFinancialExemption(Enum):
    NONE = "No established exemption"
    ADOPTED_FROM_FOSTER_CARE = "Qualifying adoption from foster care"
    NONPARENT_CARETAKER = (
        "Nonparent caretaker without legal and financial responsibility"
    )
    PROTECTIVE_SERVICES_ASSET_WAIVER = "Approved protective services asset waiver"


class ok_ccs_financial_exemption(Variable):
    value_type = Enum
    possible_values = OKCCSFinancialExemption
    default_value = OKCCSFinancialExemption.NONE
    entity = Person
    label = "Oklahoma Child Care Subsidy financial exemption for the child"
    documentation = (
        "Select a qualifying adoption from foster care, a nonparent caretaker "
        "who is not legally and financially responsible for the child, or an "
        "approved case-by-case protective services asset waiver."
    )
    definition_period = MONTH
    defined_for = StateCode.OK
    reference = (
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/child-care-services/ACF-118%20CCDF%20FFY%202025-2027%202%20Amendment%20For%20Oklahoma.pdf#page=23",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title45-vol1/pdf/CFR-2025-title45-vol1-sec98-20.pdf",
    )


def income_and_asset_exempt(spm_unit, period):
    """Return families whose eligible child waives the income and asset tests."""
    person = spm_unit.members
    exemption = person("ok_ccs_financial_exemption", period)
    exemption_type = exemption.possible_values
    return spm_unit.any(
        person("ok_ccs_eligible_child", period)
        & (
            person("is_in_foster_care", period)
            | (exemption == exemption_type.ADOPTED_FROM_FOSTER_CARE)
            | (exemption == exemption_type.NONPARENT_CARETAKER)
        )
    )
