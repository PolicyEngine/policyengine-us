from policyengine_us.model_api import *


class nd_ui_base_period_wages(Variable):
    documentation = """
    Total wages for insured work paid in the base period of the claim being
    modeled, the highest quarter included. The base period is the first four of
    the last five completed calendar quarters before the first day of the
    benefit year, which is the Sunday of the week the claim is filed (N.D.C.C.
    § 52-01-01(3) and (6)). The state's claimant guide counts from the filing
    date instead. In a week that spans two quarters, go by the Sunday. For a
    later claim, use the new claim's base period.
    - Insured work is employment for employers that the state's law covers.
      nd_ui lists what the law leaves out of employment and of wages. Enter
      gross pay, and do not stop at the yearly taxable wage limit.
    - Put pay in the quarter in which it was paid. An exception: to decide
      insured status, back pay awarded under a state or federal statute goes to
      "the quarters with respect to which" it was paid (§ 52-01-01(31)), which
      the model reads as the quarters it covers. The model's choice is to keep
      it there for the benefit amounts too, and to leave other back pay in the
      quarter in which it was paid.
    - Pay at irregular intervals, or not based on a fixed period of time, such
      as a late commission: the same section says that, to decide whether the
      wages are enough, it "must be allocated to weeks or quarters in
      accordance with regulations". We found no such regulation. The model's
      choice is to leave that pay in the quarter in which it was paid.
    - Wages earned between the end of an earlier claim's base period and the
      day that claim was filed: include them here, even for a claimant who
      loses them. What is left without them goes in
      nd_ui_base_period_wages_after_removal. nd_ui explains.
    - Work for a firm in which the claimant's spouse or child (or parent, for a
      claimant under 18) owns or controls a quarter or more, alone or together,
      directly or indirectly, or did during the job: no more than ten times the
      weekly benefit amount counts, unless the interest was ceded
      (§ 52-06-04(2)). In a corporation the claimant's own share counts too.
      The model does not apply this cap, so enter the wages after it, here and
      in the other base-period inputs.
    - On a combined-wage claim that North Dakota pays, include wages that other
      states transferred.
    - Federal civilian or military service: the law leaves it out of
      employment (§ 52-01-01(18)), but on a claim based on it, include the
      service assigned to North Dakota (5 U.S.C. §§ 8502(b) and 8521(b)). nd_ui
      says which military amount to enter.
    - For a claim that continues past January 1, leave the new year out, and
      enter the day the benefit year began as a negative number. The amount
      then stays as it is. Without that day it grows with incomes, which can
      change the result.

    Direct input; annual data cannot derive North Dakota base-period wages.
    """

    value_type = float
    # Keeps every cent: single precision loses some above $131,072.
    dtype = np.float64
    entity = Person
    label = "North Dakota UI base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ND
    reference = (
        # § 52-01-01: base period, employment, wages
        "https://ndlegis.gov/cencode/t52c01.pdf#page=1",
        "https://ndlegis.gov/cencode/t52c01.pdf#page=8",
        "https://ndlegis.gov/cencode/t52c01.pdf#page=12",
        "https://ndlegis.gov/cencode/t52c06.pdf#page=8",
        "https://www.jobsnd.com/sites/default/files/documents/jsnd-documents/UI/uiclaimantguidejsnd4003_0824%202026%20(3).pdf#page=34",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
