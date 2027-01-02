from policyengine_us.model_api import *


class ca_medi_cal_already_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "Already has Medi-Cal beyond emergency care instead of applying for it"
    definition_period = YEAR
    documentation = """
    Input for a person without satisfactory immigration status who already
    has Medi-Cal that covers more than emergencies and pregnancy. Enter it
    for each year in which that is true.

    2026 and later, for an UNDOCUMENTED, ASYLUM_APPLICANT or NONIMMIGRANT
    person aged 19 or over: most people who apply on or after January 1,
    2026 get only emergency and pregnancy-related care (WIC section
    14007.8(b)(1)). Enter true for a person who
    - was enrolled before that date and has stayed enrolled, or reenrolled
      within three months of losing coverage (section 14007.8(b)(2));
    - enrolled as a child, in any year, and has turned 19 since (DHCS letter
      25-13, page 6); or
    - is under 26 and in extended foster care, or was in foster care at 18.
      Section 14007.8(b)(3) exempts them even as new applicants, and
      California's immigration test doesn't read foster care history.
    Pregnancy and postpartum care have their own inputs.

    Before 2026, for a NONIMMIGRANT or ASYLUM_APPLICANT person: the model
    applies California's age schedule to a visa holder, or to an asylum
    applicant who is lawfully present, only if the person is already
    enrolled. Others before 2026 don't need the input.

    This only says that the person isn't a new applicant. The model still
    tests their income and applies take-up. It is meant for datasets. To say
    that a person has Medicaid now, which also bars the premium tax credit
    and CHIP, use receives_medicaid.
    """
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?sectionNum=14007.8.&lawCode=WIC",
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/25-13.pdf#page=6",
    )
