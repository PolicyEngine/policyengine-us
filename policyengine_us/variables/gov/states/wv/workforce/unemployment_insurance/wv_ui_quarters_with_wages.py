from policyengine_us.model_api import *


class wv_ui_quarters_with_wages(Variable):
    documentation = """
    Number of quarters in which the claimant earned wages in the base period
    that applies to the claim: the regular base period, or, for a claimant who
    is not eligible under it, the alternative base period, the last four
    completed calendar quarters (W. Va. Code § 21A-1A-5(b)). Work out which
    period applies, as for wv_ui_base_period_wages.

    Count a quarter if the claimant earned wages in it, even if they were paid
    later. The law asks for $2,200 "paid" in the base period and says that the
    claimant "must have earned wages in more than one quarter" of it
    (§ 21A-6-1(5)). So this count goes by when wages were earned, while
    wv_ui_base_period_wages goes by when they were paid. The model reads
    "earned" as when the work was done.
    - Work in the base period, paid after it ends: count the quarter of the
      work, even though the pay is not in wv_ui_base_period_wages.
    - Pay received in the base period for earlier work: it does not add the
      quarter in which it was paid.

    The kinds of work that count are the ones that wv_ui_base_period_wages
    lists, including work before an earlier benefit year began, service
    assigned to West Virginia on a claim based on federal service, and work in
    other states whose wages are transferred on a combined-wage claim. If an
    earlier claim used the alternative base period, its last quarter can also
    be the first quarter of this claim's regular one. Whether that quarter can
    be used again is not settled; the model counts whatever is entered.

    This is a direct input, set through the household calculator: PolicyEngine
    cannot derive it from annual data. It defaults to zero, so
    West Virginia UI pays nothing in microsimulation unless it is supplied.
    """

    value_type = int
    entity = Person
    label = "West Virginia UI base period quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.WV
    reference = (
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=6",
        "https://code.wvlegislature.gov/21A-1A-5/",
    )
