from policyengine_us.model_api import *


class LouisianaOSSCareStatus(Enum):
    REGULAR = "Regular Medicaid nursing or intermediate care facility"
    MEDICARE_SNF = "Medicare skilled nursing facility coverage"
    MAGI = "MAGI-based Medicaid coverage"
    TRANSFER_PENALTY = "Vendor payment barred by a resource transfer penalty"
    EXCESS_HOME_EQUITY = "Vendor payment barred by excess home equity"
    OTHER_FACILITY = "Other placement, including a psychiatric facility"


class la_oss_care_status(Variable):
    value_type = Enum
    possible_values = LouisianaOSSCareStatus
    default_value = LouisianaOSSCareStatus.REGULAR
    entity = Person
    label = "Louisiana OSS facility coverage and vendor payment status"
    definition_period = MONTH
    defined_for = StateCode.LA
    documentation = (
        "Coverage for a resident already identified as institutionalized. "
        "Report the applicable Medicaid vendor payment determination, "
        "including any exceptions to home equity or asset transfer limits."
    )
    reference = (
        "https://web.archive.org/web/20170212004403id_/http://dhh.louisiana.gov/assets/medicaid/MedicaidEligibilityPolicy/H-800.pdf#page=4",
        "https://web.archive.org/web/20251009123359id_/https://www.ldh.la.gov/assets/medicaid/MedicaidEligibilityPolicy/J-0000.pdf#page=3",
    )
