from policyengine_us.model_api import *


class ca_ui_base_period_wages(Variable):
    documentation = """
    Total covered wages in the four quarters of the standard base period under
    Cal. Unemp. Ins. Code § 1281. The standard base period is the first four of
    the last five completed calendar quarters (§ 1275(a)).
    - Wages an earlier claim used: leave them out. They "may not be used in
      determining that individual's benefits in any subsequent benefit year"
      (§ 1275(a)). This can come up when the earlier claim used the alternate
      base period.
    - Earlier wages that the earlier claim did not use: include them, even if
      they were paid before that claim began. They bring in the test for a
      later benefit year, which ca_ui describes.
    - Disability benefits and workers' compensation that count toward that
      test: leave them out here (§ 1277.5).
    - Federal civilian or military service: on a claim based on it, include the
      service assigned to California (5 U.S.C. §§ 8502(b) and 8521(b)). For
      military service, enter the pay and allowances in the federal schedule
      that § 8521(a)(2) describes, not actual pay or basic pay alone. Use the
      pay grade at the latest discharge or release, and the schedule that
      applied when the first claim for the new benefit year was filed.
    - A claim that continues past January 1: enter the same amount again for
      the new year. Left out, it grows with incomes, which can raise the
      maximum benefit.

    This is a direct input, set through the household calculator: PolicyEngine
    cannot derive quarterly wages from annual data. It defaults to zero.
    """

    value_type = float
    entity = Person
    label = "California UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.CA
    reference = (
        "https://www.leginfo.ca.gov/pub/07-08/bill/asm/ab_0751-0800/ab_798_bill_20071005_chaptered.html",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1275.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1277.5.",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
