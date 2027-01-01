from policyengine_us.model_api import *


class sstb_employer_tip_income(Variable):
    value_type = float
    entity = Person
    label = "Tips from specified service employers"
    unit = USD
    definition_period = YEAR
    default_value = -1
    uprating = "calibration.gov.irs.soi.employment_income_per_capita"
    documentation = (
        "The part of tip_income paid by employers in a specified service "
        "trade or business. Include all tips in tip_income. Enter zero if "
        "none came from such employers. A negative amount leaves the question "
        "to tipped_employer_is_sstb. Any other amount replaces that entry "
        "for this person alone. Also enter self_employment_tip_income for "
        "tips from your own businesses. Without it, wages count first. "
        "Entering tip_income_deduction_occupation_requirement_met as true "
        "claims Notice 2025-69 relief and overrides this exclusion."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/224#d_2_B",
        "https://uscode.house.gov/us/usc/t26/s199A/#d-2",
        "https://www.irs.gov/pub/irs-drop/n-25-69.pdf#page=15",
    )
