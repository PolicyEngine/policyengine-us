from policyengine_us.model_api import *


class ca_medi_cal_already_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "Already has Medi-Cal beyond emergency care instead of applying for it"
    definition_period = YEAR
    documentation = """
    Input for a person without satisfactory immigration status whom
    California treats as an existing member of Medi-Cal, not as a new
    applicant. Enter it for each year in which that is true.

    2026 and later, for an UNDOCUMENTED, ASYLUM_APPLICANT or NONIMMIGRANT
    person aged 19 or over: most people who apply on or after January 1,
    2026 get only emergency and pregnancy-related care (WIC section
    14007.8(b)(1)). Enter true for a person who applied before that date and
    qualified, or who enrolled before turning 19 (DHCS letter 25-13, page 6).
    Either way, the person must have kept the coverage since, or have
    reenrolled under section 14007.8(b)(2), which allows three months after
    losing it.

    Before 2026, for a NONIMMIGRANT or ASYLUM_APPLICANT person: the model
    applies California's age schedule to a visa holder, or to an asylum
    applicant who is lawfully present, only if the person is already
    enrolled. Others before 2026 don't need the input.

    This only says that the person isn't a new applicant. The model still
    tests their income and applies take-up. It is meant for datasets. To say
    that a person has Medicaid now, which also bars the premium tax credit
    and CHIP, use receives_medicaid.

    Other routes have their own inputs. Former foster youth under 26 qualify
    through was_in_foster_care, with no income test. Pregnant people qualify
    through is_pregnant. For the 12 months afterwards, enter both
    ca_medi_cal_pregnancy_coverage and when the pregnancy ended, with
    under_12_months_postpartum or count_days_postpartum.
    """
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?sectionNum=14007.8.&lawCode=WIC",
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/25-13.pdf#page=6",
    )
