from policyengine_us.model_api import *


class wv_ui_base_period_wages(Variable):
    documentation = """
    All wages paid to the claimant in the base period that applies to the claim
    (W. Va. Code § 21A-1A-7). That is the regular base period, the first four
    of the last five completed calendar quarters before the benefit year
    (§ 21A-1A-5(a)). For a claimant who is not eligible under the regular one,
    it is the alternative base period, the last four completed calendar
    quarters (§§ 21A-1A-5(b) and 21A-6-1(5)). Work out which period applies,
    then enter the wages paid in it here and the number of its quarters in
    which wages were earned, whenever paid, in wv_ui_quarters_with_wages; the
    model does not compare the two periods. The model uses these wages for the
    $2,200 test (§ 21A-6-1(5)) and to find the wage class in the § 21A-6-10
    benefit table.
    - Taxable wage base: do not stop at it. All remuneration counts here
      (§ 21A-1A-28(b)(1)).
    - An earlier West Virginia claim: include pay from before its benefit year
      began if that pay falls in this base period, even though it does not
      count toward the § 21A-6-1b test. If that claim used the alternative
      base period, its last quarter can also be the first quarter of this
      claim's regular one. Whether that quarter can be used again is not
      settled: we found no rule against it. The model counts whatever is
      entered.
    - Federal civilian or military service: on a claim based on it, include the
      service assigned to West Virginia. wv_ui says which military amount to
      enter.
    - Other states' wages: on a combined-wage claim that West Virginia pays,
      include the ones transferred to it (20 C.F.R. § 616.8(a)).
    - A claim that continues past January 1: enter the same amount again for
      the new year. Left out, it grows with incomes, which can raise the weekly
      benefit amount.

    This is a direct input, set through the household calculator: PolicyEngine
    cannot derive it from annual data. It defaults to zero, so
    West Virginia UI pays nothing in microsimulation unless it is supplied.
    """

    value_type = float
    entity = Person
    label = "West Virginia UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WV
    reference = (
        "https://code.wvlegislature.gov/21A-1A-5/",
        "https://code.wvlegislature.gov/21A-1A-7/",
        # W. Va. Code §21A-1A-5 and §21A-1A-7 (SB 246, 2009)
        "https://www.wvlegislature.gov/Bill_Text_HTML/2009_SESSIONS/RS/Bills/SB246%20SUB1%20enr.htm",
        # PDF pages 2-3 (§21A-1A-28), 6 (§21A-6-1(5)), 10 (§21A-6-10(a))
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=2",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
    )
