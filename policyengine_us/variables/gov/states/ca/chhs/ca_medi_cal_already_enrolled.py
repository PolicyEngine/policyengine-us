from policyengine_us.model_api import *


class ca_medi_cal_already_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "Already has full-scope Medi-Cal instead of applying for it"
    definition_period = YEAR
    documentation = """
    Input for a person without satisfactory immigration status who already
    has full-scope Medi-Cal. From January 1, 2026, WIC section 14007.8(b)(1)
    limits people aged 19 and over who apply on or after that date to
    emergency and pregnancy-related care. For 2026 and later, enter true for
    a person who had full-scope Medi-Cal when 2025 ended and has kept it,
    or who reenrolled within the three months that section 14007.8(b)(2)
    allows.

    This only says that the person isn't a new applicant. The model still
    tests their income and applies take-up. It is meant for datasets, which
    set it once as they set takes_up_medicaid_if_eligible. To say that a
    person has Medicaid now, which also bars the premium tax credit and
    CHIP, use receives_medicaid.
    """
    reference = "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?sectionNum=14007.8.&lawCode=WIC"
