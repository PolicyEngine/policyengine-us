from policyengine_us.model_api import *


class ok_ui_weekly_benefit_amount(Variable):
    """Oklahoma UI weekly benefit amount under 40 O.S. 2-104(A): one
    twenty-third of the taxable wages paid in the base-period quarter in
    which the taxable wages were highest, at least $16 and at most the
    2-104(B) maximum, rounded down to the dollar under 2-102.
    """

    value_type = float
    entity = Person
    label = "Oklahoma UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OK
    reference = (
        # PDF pages 54-55
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.pdf#page=54",
        "https://www.oklahoma.gov/content/dam/ok/en/oesc/documents/forms/OES-339.pdf#page=4",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ok.oesc.unemployment_insurance.wba
        wages_cents = np.round(
            person("ok_ui_high_quarter_taxable_wages", period) * 100
        ).astype(int)
        # 40 O.S. 2-102 and 2-104: divide, then round down once to dollars.
        # Candidate: us-ok:ui-2026-handbook-example-maximum
        unbounded = (wages_cents // p.divisor) // 100
        return min_(max_(unbounded, p.min_amount), p.max_amount)
