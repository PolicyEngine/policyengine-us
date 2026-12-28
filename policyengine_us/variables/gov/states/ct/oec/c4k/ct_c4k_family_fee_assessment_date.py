from policyengine_us.model_api import *


class ct_c4k_family_fee_assessment_date(Variable):
    value_type = date
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.CT
    label = (
        "Effective date of the current Connecticut Care 4 Kids family fee assessment"
    )
    documentation = (
        "Enter the effective date of the latest application, redetermination, "
        "or reassessment after an ongoing income decrease for each covered month. "
        "From October 2024, a missing or future date uses current income and, "
        "in October through December, September's standard unless the family "
        "could only enter under the October limit. If the prior assessment "
        "year has no countable income in that month, current income is used "
        "with the assessment standard."
    )
    default_value = date.max
    reference = (
        "https://www.ctoec.org/forms-documents/c4k-annual-state-median-incomes-transmittal-fy-2025.pdf#page=2",
        "https://www.ctoec.org/care-4-kids-regulations/#parent-fee",
    )
