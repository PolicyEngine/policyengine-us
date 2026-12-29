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
        "could only enter under the October limit. Dates before model coverage "
        "are treated as missing. Supply prior state and complete income for "
        "nonzero prior pay. Positive benefits alone can look like an assessment "
        "without earnings. For each covered month with a prior-year assessment, "
        "confirm zero with ct_c4k_zero_income_at_assessment or enter zero "
        "countable income directly for the assessment month. An unconfirmed "
        "zero uses current income with the assessment standard, estimated "
        "using current family size if the earlier CT standard is missing."
    )
    default_value = date.max
    reference = (
        "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_17bSubtitle_17b-749Section_17b-749-13/",
        "https://www.ctoec.org/wp-content/uploads/2024/10/Family-Fee-Transmittal-Update.pdf#page=2",
        "https://www.ctoec.org/forms-documents/c4k-annual-state-median-incomes-transmittal-fy-2025.pdf#page=2",
        "https://www.ctoec.org/care-4-kids-regulations/#parent-fee",
    )
