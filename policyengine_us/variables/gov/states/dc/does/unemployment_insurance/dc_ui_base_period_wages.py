from policyengine_us.model_api import *


class dc_ui_base_period_wages(Variable):
    documentation = """
    Total covered wages received in the base period of the claim being modeled,
    the highest quarter included. The base period is the first four of the last
    five completed calendar quarters before the benefit year (D.C. Code
    § 51-101(6)(A)). For a later claim, use the new claim's base period.
    - Put pay in the quarter in which it was received, not the one in which it
      was earned. Enter gross pay, and do not stop at the yearly taxable wage
      limit. dc_ui lists what counts as wages and which work is covered.
    - Include wages received between the end of an earlier claim's base period
      and the start of its benefit year, even for a claimant who loses them.
      What is left without them goes in dc_ui_base_period_wages_after_removal.
    - Leave out wages in the base period of an earlier claim that was set up on
      the alternative base period, whatever was earned since
      (§ 51-101(6)(B)). dc_ui says what is not settled about this.
    - Severance, pay in place of notice and back pay: whether they are
      base-period wages is not settled. 7 DCMR 321.11 calls severance
      "earnings", which is a wider term than wages, but has employers report it
      with wages. A 2009 decision left the question open for severance (980
      A.2d 1066). § 51-107(c)(2) speaks of "wages received in lieu of notice of
      dismissal", but only to reduce a week's benefits. The model counts
      whatever is entered. If you include such pay, go by payday as for other
      pay, in the wages left too.
    - On a combined-wage claim, include wages that other states transferred to
      D.C. (20 C.F.R. § 616.8(a)). On a claim based on federal civilian or
      military service, include the service assigned to D.C. (5 U.S.C.
      §§ 8502(b) and 8521(b)). dc_ui says which military amount to enter.
    - For a claim that continues past January 1, leave the new year out, and
      enter the day the benefit year began as a negative number. The amount
      then stays as it is. Without that day it grows with incomes, which can
      change the result.

    Direct input, zero by default; annual data cannot derive base-period wages.
    """

    value_type = float
    # Keeps every cent: single precision loses some above $131,072.
    dtype = np.float64
    entity = Person
    label = "District of Columbia UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-101",
        "https://code.dccouncil.gov/us/dc/council/code/sections/51-107",
        # 7 DCMR 321, what employers report as wages
        "https://dcregs.dc.gov/Common/DCMR/RuleList.aspx?ChapterNum=7-3",
        # 980 A.2d 1066 (D.C. 2009), No. 07-AA-156
        "https://caselaw.findlaw.com/court/dc-court-of-appeals/1263185.html",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
