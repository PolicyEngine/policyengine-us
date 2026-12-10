from policyengine_us.model_api import *


class nj_ui_weekly_payable(Variable):
    """Benefit payable for one claimed week under N.J.S.A. 43:21-3(b): the
    weekly benefit rate, dependency allowance included, less remuneration in
    excess of the greater of 20% of that rate (fractional part of a dollar
    omitted) or $5, computed to the next lower dollar. Remuneration keeps its
    cents; only the disregard and the payment are rounded down. The NJDOL
    employer handbook drops the cents from gross wages first (source-conflict
    candidate us-nj:ui-partial-earnings-fractional-dollar), and N.J.A.C.
    12:17-7.1(c) pays 120% of the rate minus remuneration (candidate
    us-nj:ui-partial-benefit-regulation-formula); the model follows the
    statute. Under § 43:21-19(m)(1)(A) and (m)(2), a week whose remuneration
    above the same disregard reaches the weekly benefit rate is not a week of
    unemployment, so earnings at or above the rate plus the disregard pay $0.
    Hours worked are not tested (see nj_ui).
    """

    value_type = float
    entity = Person
    label = "New Jersey UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "nj_ui_monetarily_eligible"
    reference = (
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41223?f=templates$fn=document-frameset.htm",
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41289?f=templates$fn=document-frameset.htm",
        "https://www.nj.gov/labor/myunemployment/before/about/calculator/index.shtml",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.dol.unemployment_insurance.partial
        weekly_benefit_amount = person("nj_ui_weekly_benefit_amount", period)
        earnings = max_(person("nj_ui_gross_weekly_earnings", period), 0)
        # § 43:21-3(b) and § 43:21-19(m)(2): the greater of 20% of the weekly
        # benefit rate, fractional part of a dollar omitted, or $5.
        # Candidate: us-nj:ui-partial-benefit-regulation-formula
        disregard = max_(
            np.floor(weekly_benefit_amount * p.disregard_rate),
            p.minimum_disregard,
        )
        # Remuneration keeps its cents; the payment is computed to the next
        # lower multiple of $1.00.
        # Candidate: us-nj:ui-partial-earnings-fractional-dollar
        excess_earnings = max_(earnings - disregard, 0)
        payment = np.floor(max_(weekly_benefit_amount - excess_earnings, 0))
        # § 43:21-19(m)(1)(A): a week is one of unemployment only while the
        # remuneration above the disregard is less than the weekly benefit rate.
        return where(earnings < weekly_benefit_amount + disregard, payment, 0)
