from policyengine_us.model_api import *


class nj_ui_base_weeks(Variable):
    """Base weeks in the standard base year under N.J.S.A. 43:21-19(t)(3):
    calendar weeks in which the claimant earned from an employer at least 20
    times the minimum wage in effect on October 1 of the year before the
    benefit year begins, rounded up to a dollar ($303 for benefit years
    beginning in 2025, $310 in 2026, $319 in 2027). A week with more than one
    employer counts once for each employer paying at least that amount. Count
    weeks in the same four quarters as nj_ui_base_period_wages. For example,
    for a benefit year beginning in 2026, 30 weeks at $400 and 10 weeks at
    $250 from one employer give 30 base weeks and $14,500 of base-period
    wages. This direct input cannot be derived from annual data and defaults
    to 0.
    """

    value_type = int
    entity = Person
    label = "New Jersey UI base weeks"
    unit = "week"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NJ
    reference = (
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41289?f=templates$fn=document-frameset.htm",
        "https://www.nj.gov/labor/ea/employer-services/rate-info/",
    )
