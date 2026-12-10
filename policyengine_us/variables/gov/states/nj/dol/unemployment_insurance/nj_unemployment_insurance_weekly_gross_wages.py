from policyengine_us.model_api import *


class nj_unemployment_insurance_weekly_gross_wages(Variable):
    value_type = float
    entity = Person
    label = (
        "New Jersey unemployment insurance weekly gross wages while claiming benefits"
    )
    unit = USD
    documentation = (
        "Countable gross remuneration, with cents, paid or payable to the "
        "claimant for each week claimed, before the partial-benefit earnings "
        "disregard. Leave out pay the statute excludes under the rules in "
        "effect for the claim: money a county board of elections pays for "
        "work as a board worker on an election day or during early voting "
        "(N.J.S.A. 43:21-19(m)(2); from July 22, 2026, P.L.2026, c.47 also "
        "covers mail-in ballot processing and excludes the board's pay only "
        "when it does not exceed $1,000 in a calendar year), and remuneration from "
        "self-employment paid to a claimant receiving a self-employment "
        "assistance allowance (N.J.S.A. 43:21-3(b))."
    )
    definition_period = YEAR
    default_value = 0
    reference = (
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=10",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=137",
        "https://pub.njleg.state.nj.us/Bills/2026/AL26/47_.PDF#page=15",
        "https://www.nj.gov/labor/myunemployment/help/faqs/reducebenefits.shtml",
    )
    defined_for = StateCode.NJ
