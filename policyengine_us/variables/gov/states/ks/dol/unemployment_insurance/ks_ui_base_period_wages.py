from policyengine_us.model_api import *


class ks_ui_base_period_wages(Variable):
    documentation = """
    Total wages for insured work paid in the base period of the claim being
    modeled, the highest quarter included. The base period is the first four of
    the last five completed calendar quarters before the benefit year (K.S.A.
    44-703(b)). For a later claim, use the new claim's base period, not the
    earlier one's, unless the separation-pay exception in ks_ui applies.
    - Insured work is "employment for employers" (44-703(r)). ks_ui lists what
      the law leaves out. Enter gross pay, and do not stop at the yearly
      taxable wage limit. Total wages include pay above the limit that applied
      through 2025 (44-703(a)(3)). Counting it from 2026 on, and in the maximum
      benefit, is the model's choice.
    - Put pay in the quarter in which it was paid. The law treats pay still
      owed 21 days after its pay period as paid on the 21st day (44-703(o)).
      Back pay from an award or a settlement goes instead to the weeks that the
      award or agreement names. If that names none, it goes to the weeks when,
      in the secretary's judgment, it would have been paid (44-703(o)).
    - Severance, separation pay, pay in place of notice, bonuses and similar
      pay that first come due after a job ends, whatever the reason: leave them
      out of the three base-period inputs and the three for the wages left.
      "For the purposes of this section", 44-704(f)(2)(C) leaves out of wages
      "severance pay, separation pay, bonuses, wages in lieu of notice or
      remuneration of a similar nature that is payable after the severance of
      the employment relationship". That section sets the weekly benefit amount
      and the maximum benefit. The model still counts ordinary pay for work
      done, such as wages for the last days or commissions.
    - An exception: severance paid as scheduled, with all other benefits kept
      up as if the job had not ended, is wages (44-704(f)(1)(B)). Include it.
      But leave out severance in place of notice under the federal WARN Act:
      44-704(f)(2)(B) says that it is not wages and makes no such exception.
    - Bonuses that came due while the job lasted are wages (44-703(o)): include
      them, even if they were paid after it ended.
    - Leaving pay that first comes due after a job ends out of every test is
      the model's choice, because it has one total for all of them. The
      30-times and two-quarter tests are in 44-705(e), which has no such rule.
      The model can wrongly refuse a claimant who needs that pay to meet them.
      The rule does not reach the eight-times test either, which is also in
      44-705(e); ks_ui covers it.
    - Wages earned between the end of an earlier claim's base period and the
      day that claim was filed: include them here, even for a claimant who
      loses them. What is left without them goes in
      ks_ui_base_period_wages_after_removal. ks_ui explains.
    - Leave out wages from a job that ended in a discharge for gross misconduct
      connected with the work, whose credits the law cancels (44-706(b)).
    - On a combined-wage claim, include wages that other states transferred to
      Kansas (20 C.F.R. § 616.8(a)).
    - Federal civilian or military service: the law leaves it out of
      "employment" (44-703(i)(4)), but on a claim based on it, include the
      service assigned to Kansas (5 U.S.C. §§ 8502(b) and 8521(b)). ks_ui says
      which military amount to enter.
    - For a claim that continues past January 1, leave the new year out, and
      enter the day the benefit year began as a negative number. The amount
      then stays as it is. Without that day it grows with incomes, which can
      change the result.

    Direct input; annual data cannot derive Kansas base-period wages.
    """

    value_type = float
    # Keeps every cent: single precision loses some above $131,072.
    dtype = np.float64
    entity = Person
    label = "Kansas UI base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KS
    reference = (
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0003.html",
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0004.html",
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0005.html",
        "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0006.html",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
