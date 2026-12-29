from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_continuing_claims import (
    benefits_already_paid,
    has_weeks_entered,
    is_last_years_claim,
)


class nj_ui_benefits_already_paid(Variable):
    documentation = """
    Benefits paid on this claim before January 1. For a continuing claim,
    use the amount entered, including zero. If it is missing, use last year's
    nj_ui when the start days and weeks entered identify the same claim.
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
        # N.J.S.A. 43:21-19(d) gives the benefit year 364 days.
        return benefits_already_paid(
            person,
            period,
            is_last_years_claim(person, period, 52 * 7, is_entered=has_weeks_entered),
            read_benefit=lambda claims: person("nj_ui", period.last_year),
            already_paid="nj_ui_benefits_already_paid",
            entered="unemployment_insurance_benefits_already_paid",
        )
