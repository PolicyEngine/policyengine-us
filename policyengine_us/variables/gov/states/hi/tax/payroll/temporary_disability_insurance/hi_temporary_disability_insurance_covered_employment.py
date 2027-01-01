from policyengine_us.model_api import *


class HawaiiTDIEmploymentCoverage(Enum):
    UNKNOWN = "Coverage unknown"
    COVERED = "Covered Hawaii employment"
    NOT_COVERED = "Employment outside Hawaii TDI coverage"


class hi_temporary_disability_insurance_covered_employment(Variable):
    value_type = Enum
    possible_values = HawaiiTDIEmploymentCoverage
    default_value = HawaiiTDIEmploymentCoverage.UNKNOWN
    entity = Person
    label = "Employment covered by Hawaii temporary disability insurance"
    definition_period = YEAR
    documentation = (
        "Whether wages, weeks and hours reported for this year came from Hawaii "
        "employment under HRS 392-4. Enter NOT_COVERED for a year entirely "
        "outside coverage to exclude that year's contribution. Enter coverage "
        "separately for the prior year to override the residence proxy. "
        "When omitted, the following year's TDI eligibility calculation uses "
        "the state that the person's own household entered for that history "
        "year as a proxy. If that household entered no state for the year, the "
        "history is treated as Hawaii employment. UNKNOWN acts like a blank."
    )
    reference = "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0392/HRS_0392-0004.htm"
