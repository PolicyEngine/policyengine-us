from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states.nj.dol.unemployment_insurance._claim import (
    claim_amount,
)


class nj_ui_monetarily_eligible(Variable):
    documentation = """
    Whether a claimant meets New Jersey's monetary tests. Both are needed:
    - Base-year test, N.J.S.A. 43:21-4(e)(4): at least 20 base weeks in the
      base year, or, failing that, base-year remuneration of at least the
      alternative earnings amount, 1,000 times the minimum wage in effect on
      October 1 of the prior year rounded up to $100 ($15,500 in 2026, $16,000
      in 2027).
    - With an earlier benefit year, the § 43:21-4(e)(6) test of pay and weeks
      of work since that year began (nj_ui_meets_requalifying_test).

    Agricultural-crop eligibility (§ 43:21-4(e)(5)) is not modeled.

    The formula also checks that the two wage-record inputs could describe a
    real base period. Base-period wages must be at least base weeks times the
    applicable base-week amount because every week included in the base-week
    count necessarily contributes at least that much remuneration to total
    base-period wages. This input identity is not an additional statutory
    eligibility test; it prevents benefits from being calculated from a
    contradictory wage record and applies whichever statutory branch qualifies
    the claimant.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for New Jersey UI"
    definition_period = YEAR
    defined_for = StateCode.NJ
    reference = (
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41225?f=templates$fn=document-frameset.htm",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=18",
        "https://www.nj.gov/labor/myunemployment/before/about/who/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.dol.unemployment_insurance.eligibility
        base_weeks = person("nj_ui_base_weeks", period)
        wages = claim_wages(person)("nj_ui_base_period_wages", period)
        # Compare whole cents in float64 so float32 inputs immediately below a
        # cent boundary cannot be rounded onto that boundary.
        wages_cents = np.round(np.asarray(wages, dtype=np.float64) * 100)
        base_week_amount = claim_amount(
            person, period, parameters, lambda ui: ui.eligibility.base_week_amount
        )
        alternative = claim_amount(
            person, period, parameters, lambda ui: ui.eligibility.alternative_earnings
        )
        required_wages_cents = base_weeks * np.round(np.float64(base_week_amount) * 100)
        consistent_wage_record = wages_cents >= required_wages_cents
        base_year_test = (base_weeks >= p.base_weeks) | (
            wages_cents >= np.round(np.float64(alternative) * 100)
        )
        # § 43:21-4(e)(6): pay and work since an earlier benefit year began.
        requalifying_test = person("nj_ui_meets_requalifying_test", period)
        return consistent_wage_record & base_year_test & requalifying_test
