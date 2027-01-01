from policyengine_us.model_api import *


class ky_ui_last_two_quarters_wages(Variable):
    value_type = float
    entity = Person
    label = "Kentucky UI wages in the last two quarters of the base period"
    documentation = """
    Wages paid in the last two quarters of the base period, "the last six (6)
    months" of it (KRS 341.350(6)). ky_ui_base_period_wages says which wages to
    enter, including leave pay, other lump sums, federal service and wages
    transferred from other states. Leave out wages that another state already
    used to set up a benefit year (20 C.F.R. § 616.9(b)(1)). Take nothing out
    for an earlier Kentucky claim.

    For a claim that continues past January 1, enter the same amount again for
    the new year. Left out, it grows with incomes.

    This is a direct input: PolicyEngine cannot derive it from annual income
    data. It defaults to zero.
    """
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=56868#page=1",
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=32243#page=1",
        "https://www.law.cornell.edu/cfr/text/20/616.9",
    )
