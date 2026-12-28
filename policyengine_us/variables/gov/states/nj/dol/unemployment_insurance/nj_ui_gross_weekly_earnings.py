from policyengine_us.model_api import *


class nj_ui_gross_weekly_earnings(Variable):
    documentation = """
    Remuneration paid or payable to the claimant for one representative
    claimed week, with cents, before the N.J.S.A. 43:21-3(b) disregard. Stored
    at the annual period but holds a single weekly amount, applied to every
    week in weeks_unemployed; claims whose weeks have different earnings are
    not modeled. Enter the week's gross pay here and not in
    nj_ui_base_period_wages: a claimant paid $100.75 for part-time work in a
    claimed week enters 100.75.

    Leave out pay the statute excludes under the law in force for that week:
    self-employment remuneration of a claimant receiving a self-employment
    assistance allowance (§ 43:21-3(b)), and county board of elections pay
    under § 43:21-19(m)(2). Before July 22, 2026 that exclusion covers the
    board's pay for work as a temporary board worker on an election day or
    during the early voting period. From July 22, 2026, P.L.2026, c.47 also
    covers work during the period for processing mail-in ballots, but only
    while the board's compensation to the worker does not exceed $1,000 in the
    calendar year; above that limit, the board's pay counts as remuneration.
    N.J.A.C. 12:17-8.12(b) and NJDOL's calculator page give no such limit for
    election-day pay; the model follows the statute.

    For a claim that continues past January 1, enter the new year's amount even
    if it has not changed. Left out, it grows with incomes.

    This direct weekly input cannot be derived from annual data and defaults
    to 0.
    """

    value_type = float
    entity = Person
    label = "New Jersey UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    # Candidate: us-nj:ui-election-board-pay-limit
    default_value = 0
    defined_for = StateCode.NJ
    reference = (
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41223?f=templates$fn=document-frameset.htm",
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41289?f=templates$fn=document-frameset.htm",
        # PDF page 15
        "https://pub.njleg.state.nj.us/Bills/2026/AL26/47_.PDF#page=15",
        # N.J.A.C. 12:17-8.12(b)
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_regs.pdf#page=76",
        "https://www.nj.gov/labor/myunemployment/before/about/calculator/",
    )
