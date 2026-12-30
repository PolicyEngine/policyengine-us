from policyengine_us.model_api import *


class de_ui_base_period_wages(Variable):
    documentation = """
    Total wages paid in the base period of the claim being modeled, the two
    highest quarters included. The base period is the first four of the last
    five completed calendar quarters before the benefit year (19 Del. C.
    § 3302(3)). Count them back from the Sunday of the week the claim is filed.
    For a later claim, use the new claim's base period, not the earlier one's.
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
    - A claim that continues past January 1: enter the same amount again for
      the new year. Left out, it grows with incomes, which can change the
      result.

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
