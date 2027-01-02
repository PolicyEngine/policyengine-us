from policyengine_us.model_api import *


class sd_ui_base_period_wages(Variable):
    documentation = """
    Total wages for insured work paid in the base period of the claim being
    modeled, the highest quarter included. The base period is the first four of
    the last five completed calendar quarters before the benefit year
    (SDCL § 61-1-1(2)). Count back from the Sunday on which the claim takes
    effect, normally the Sunday of the week in which it is filed. sd_ui
    explains. For a later claim, use the new claim's base period, not the
    earlier one's.
    - Insured work is "employment for employers" (§ 61-1-1(15)). sd_ui lists
      what the law leaves out. Enter gross pay, and do not stop at $15,000 a
      year from one employer. That is the model's choice, which sd_ui explains.
    - Put pay in the quarter in which it was paid: §§ 61-6-2 and 61-6-4 count
      "wages paid".
    - Severance: include it only if the employer was legally required to pay it
      (§ 61-1-50).
    - Wages earned between the end of an earlier claim's base period and the
      day that claim was filed: include them here, even for a claimant who
      loses them. What is left without them goes in
      sd_ui_base_period_wages_after_removal. sd_ui explains.
    - Leave out any quarter that was in the base period of an earlier valid
      claim, here and in the other three base-period inputs. The law says that
      "no calendar quarter used in one base period of a valid claim may be used
      in a subsequent base period" (§ 61-1-1(2)), and pay earned since does not
      bring it back. This matters mainly after a claim that used the four
      latest quarters. Whether another quarter takes its place is not settled.
    - On a combined-wage claim, include wages that other states transferred to
      South Dakota (20 C.F.R. § 616.8(a)).
    - Federal civilian or military service: include it on a claim based on it.
      sd_ui says which military amount to enter.
    - A claim that continues past January 1: leave the new year out, and enter
      the day the benefit year began as a negative number. The amount then stays
      as it is. Without that day it grows with incomes, which can change the
      result. sd_ui explains.

    Direct input; annual data cannot derive South Dakota base-period wages.
    """

    value_type = float
    # Keeps every cent: single precision loses some above $131,072.
    dtype = np.float64
    entity = Person
    label = "South Dakota UI base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.SD
    reference = (
        "https://sdlegislature.gov/api/Statutes/61-1.html?all=true",
        "https://sdlegislature.gov/api/Statutes/61-6-2.html",
        "https://sdlegislature.gov/api/Statutes/61-6-4.html",
        "https://sdlegislature.gov/api/Statutes/61-6-8.html",
        "https://sdlegislature.gov/api/Statutes/61-6-36.html",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
    )
