from policyengine_us.model_api import *


class ca_ui_exempt_from_requalifying_test(Variable):
    value_type = bool
    entity = Person
    label = "Exempt from the California UI requalifying test"
    documentation = """
    Whether a claimant with an earlier California claim does not have to meet
    the wage and work test for a later benefit year (Cal. Unemp. Ins. Code
    §§ 1277 and 1277.1). Mark it true in either of these cases. Left false, the
    default, every claimant with an earlier benefit year is tested.

    1. No unused earlier wages. Section 1277 applies only "if the base period
    of a new claim includes wages which were paid prior to the effective date
    of, and not used in the computation of the award for, a previous valid
    claim".
    - Look for wages that were paid before the earlier claim began, that the
      earlier claim did not use, and that fall in the new claim's base period.
      Mark this input true if there are none. If the state corrected the wages
      that the earlier claim used, go by the latest determination. The law does
      not settle that case, so this is the model's choice.
    - On the standard base period there are none when the new claim begins six
      or more calendar quarters after the quarter in which the earlier claim
      began. Example: the earlier claim began in January to March 2025, and the
      new one begins in July 2026 or later.
    - If the new claim begins sooner, there usually are some, because the base
      period leaves out the last completed quarter before a claim. Check all
      the same: left unmarked, the test can refuse a claimant it does not
      cover, because it measures other weeks than the base period does and
      counts pay from work that is not covered.
    - This case is not open if the earlier claim used the alternate base
      period. Section 1277.1 then asks for the test without looking for unused
      wages. The award notice (DE 429Z, item 10) shows which base period a
      claim used. Whether that section reaches a new claim filed years later is
      not settled. The model's choice is to test it.

    2. Disability with no benefits paid. During the 52 weeks that began with
    the earlier claim, the claimant "did not receive benefits under this part,
    and was disabled and was entitled to receive, wage loss benefits under Part
    2 (commencing with Section 2601) of this division or under Division 4
    (commencing with Section 3201) of the Labor Code, or under any workers'
    compensation law, employer's liability law, or disability insurance law of
    any other state or of the federal government" (§ 1277(b)).
    - All of these must hold: no regular unemployment insurance paid on the
      earlier claim, a disability, and a right to those benefits. Part 2 is
      state disability insurance, and Division 4 is workers' compensation.
    - Section 1277.1(a)(2) has the same exception after a claim on the
      alternate base period.
    - Not settled: how long the disability must last, and whether benefits that
      were paid and later repaid count as received. A 2019 court of appeal
      decision (No. H043742, page 14) describes the group as disabled "for the
      entire benefit year", but its claimant had been paid benefits, so it did
      not decide this. The model follows what is marked.

    A later year without its own value keeps the last one entered, so check it
    again for a different claim. This is a direct input, set through the
    household calculator: PolicyEngine cannot derive it from annual data.
    """
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.CA
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1275.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1277.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1277.1.",
        "https://edd.ca.gov/en/UIBDG/Miscellaneous_MI_15",
        "https://edd.ca.gov/siteassets/files/pdf_pub_ctr/de429z.pdf#page=2",
        "https://cases.justia.com/california/court-of-appeal/2019-h043742.pdf#page=14",
    )
