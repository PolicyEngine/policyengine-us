from policyengine_us.model_api import *


class ct_c4k_zero_income_at_assessment(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.CT
    default_value = False
    label = "Zero countable income confirmed at the prior Connecticut Care 4 Kids assessment"
    documentation = (
        "Enter the assessment date and set this to true for each payment month "
        "covered by a prior-year assessment of zero countable income. False "
        "means unspecified. An identifiable zero entered directly for the "
        "assessment month also confirms zero. Otherwise a zero uses current "
        "income. Positive assessment income takes precedence. For nonzero pay "
        "supply prior state and complete income, since benefits alone can "
        "look like a household without earnings."
    )
    reference = (
        "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_17bSubtitle_17b-749Section_17b-749-13/",
        "https://www.ctoec.org/wp-content/uploads/2024/10/Family-Fee-Transmittal-Update.pdf#page=2",
        "https://www.ctoec.org/forms-documents/c4k-annual-state-median-incomes-transmittal-fy-2025.pdf#page=2",
    )
