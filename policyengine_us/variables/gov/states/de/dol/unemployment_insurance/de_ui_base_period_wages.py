from policyengine_us.model_api import *


class de_ui_base_period_wages(Variable):
    documentation = """
    Total wages paid in the base period of the claim being modeled, the two
    highest quarters included. Use the base period that applies to the claim (19
    Del. C. § 3302(3)):
    1. The regular one: the first four of the last five completed calendar
       quarters before the benefit year.
    2. The alternate one: the four latest completed calendar quarters. It is only
       for a claimant with "insufficient wages" in the regular one "to become
       eligible for benefits". That means less than $720 (§ 3315(6)a.).
    Count the quarters back from the Sunday of the week the claim is filed, and
    describe the same base period in every wage input. The model does not choose
    between the two or check the choice. A claimant who qualifies on the regular
    one uses it, even if the alternate one would pay more. For example, a claim
    filed on February 10, 2026 has the regular base period October 2024 to
    September 2025 and the alternate one January to December 2025. A claimant
    whose only pay is $9,200 in November 2025 has nothing in the regular one, so
    enter $9,200 from the alternate one.

    For a later claim, use the new claim's base period, not the earlier one's.
    First see which wages in the regular one count: all of them if the claimant
    meets the 10-times test there, and otherwise those left without the wages lost
    because of the earlier claim (§ 3315(6)b.). If less than $720 counts, the
    alternate one applies, whether the test was met or not. The law
    says that the lost wages may not "be considered as wages in a subsequent base
    period", so the model does not count them here either. We found no decision on
    this. Having no work since an earlier
    year that paid benefits is not a lack of wages, so the alternate base period
    does not cure it.

    The law compares this total with $720 and with 36 times the weekly benefit
    amount (§ 3315(6)a.), and half of it caps the benefits (§ 3313(o)).
    - Put pay in the quarter in which it was paid, not the one in which it was
      earned. Pay set apart so that the worker could draw it at any time counts
      as paid then (19 DE Admin. Code 1202 § 2.0).
    - Enter gross pay from employers that Delaware's law covers, above the
      yearly taxable limit too. Include tips, commissions, bonuses, holiday
      pay, back pay awards, severance ("dismissal payments") and the value of
      noncash pay (§ 3302(27)). An employer's wages count only if it became a
      covered employer before the benefit year began (§ 3315(6)a.).
    - Leave out what § 3302(28)(B) to (F) says is not wages, and work that the
      law does not cover. de_ui lists both.
    - Vacation pay and attendance bonuses are left out only if they were "paid
      during or incident to any period of unemployment" (§ 3302(28)(D) and
      (E)). Whether vacation pay cashed out when a job ends always is, is not
      settled.
    - Wages paid after an earlier claim's base period and before the day that
      claim was filed: include them here, even for a claimant who loses them.
      What is left without them goes in
      de_ui_base_period_wages_after_removal. de_ui explains.
    - Federal civilian or military service: leave it out of an ordinary claim.
      On a claim based on it, include the service assigned to Delaware (5
      U.S.C. §§ 8502(b) and 8521(b)). de_ui says which military amount to
      enter.
    - For a claim that continues past January 1, leave the new year out, and
      enter the day the benefit year began as a negative number. The amount
      then stays as it is. Without that day it grows with incomes, which can
      change the result.

    Direct input; annual data cannot derive Delaware base-period wages.
    """

    value_type = float
    entity = Person
    label = "Delaware UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.DE
    reference = (
        # 19 Del. C. §§ 3313(o) and 3315(6)a.
        "https://delcode.delaware.gov/title19/c033/sc02/index.html",
        # 19 Del. C. § 3302(3), (27) and (28), base period and wages
        "https://delcode.delaware.gov/title19/c033/sc01/index.html",
        # 19 DE Admin. Code 1202 § 2.0, wages paid
        "https://regulations.delaware.gov/api/AdminCode/title19/1202/d27f654d-b58c-4057-95cc-ff7e8c264e59#page=1",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
