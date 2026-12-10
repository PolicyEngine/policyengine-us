from policyengine_us.model_api import *


class nj_unemployment_insurance_weekly_gross_wages(Variable):
    value_type = float
    entity = Person
    label = (
        "New Jersey unemployment insurance weekly gross wages while claiming benefits"
    )
    unit = USD
    # Candidate: us-nj:ui-election-board-pay-limit
    documentation = (
        "Countable gross remuneration, with cents, paid or payable to the "
        "claimant in a representative claimed week, before the partial-benefit "
        "earnings disregard; the model applies this one constant amount to "
        "every week claimed. Leave out pay the statute excludes under the law "
        "in force for that representative week: remuneration from "
        "self-employment paid to a claimant receiving a self-employment "
        "assistance allowance (N.J.S.A. 43:21-3(b)), and county board of "
        "elections pay under N.J.S.A. 43:21-19(m)(2). Before July 22, 2026, "
        "that subsection excludes the board's pay for work as a board worker "
        "on an election day or during the early voting period. From July 22, "
        "2026, P.L.2026, c.47 excludes the board's pay to a temporary board "
        "worker for work on an election day, during the early voting period "
        "or during the period for processing mail-in ballots, but only when "
        "the board's compensation to the worker does not exceed $1,000 in the "
        "calendar year; above that limit, the board's pay counts as "
        "remuneration."
    )
    definition_period = YEAR
    default_value = 0
    reference = (
        # PDF pages 10, 137
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=10",
        "https://pub.njleg.state.nj.us/Bills/2026/AL26/47_.PDF#page=15",
        "https://www.nj.gov/labor/myunemployment/help/faqs/reducebenefits.shtml",
    )
    defined_for = StateCode.NJ
