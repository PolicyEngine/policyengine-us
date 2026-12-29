from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_continuing_claims import (
    benefits_already_paid,
    has_weeks_entered,
    is_last_years_claim,
)


class nj_ui_benefits_already_paid(Variable):
    documentation = """
    Benefits paid on this claim before January 1. For a continuing claim,
    enter unemployment_insurance_benefits_already_paid, including zero.
    A blank or -1 uses last year's nj_ui only for a matching claim, limited
    to full weeks elapsed at last year's weekly payable amount. Enter only
    weeks on this claim and report partial work in nj_ui_gross_weekly_earnings
    for each year. Without a match the estimate is zero.
    """
    value_type = float
    entity = Person
    label = "New Jersey UI paid on the claim before this year"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NJ
    reference = (
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41223?f=templates$fn=document-frameset.htm",
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=124",
    )

    def formula(person, period, parameters):
        def estimate(claims):
            # § 43:21-19(d) gives the claim 364 days. A week crossing
            # January 1 ends this year, as in nj_ui.
            start = person("unemployment_insurance_benefit_year_start_day", period)
            elapsed = np.minimum(-np.minimum(start.astype(np.int64), 0) // 7, 52)
            weekly = person("nj_ui_weekly_payable", period.last_year)
            return min_(person("nj_ui", period.last_year), elapsed * weekly)

        return benefits_already_paid(
            person,
            period,
            is_last_years_claim(person, period, 52 * 7, is_entered=has_weeks_entered),
            read_benefit=estimate,
            already_paid="nj_ui_benefits_already_paid",
            entered="unemployment_insurance_benefits_already_paid",
        )
