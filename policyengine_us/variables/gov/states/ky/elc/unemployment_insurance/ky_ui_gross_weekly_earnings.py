from policyengine_us.model_api import *


class ky_ui_gross_weekly_earnings(Variable):
    value_type = float
    entity = Person
    label = "Kentucky UI gross weekly earnings during a partial unemployment week"
    documentation = """
    Gross earnings in a week of partial unemployment. The model assumes the
    same amount in every claimed week. Include self-employment earnings, which
    KRS 341.390(1) counts here.

    For a claim that continues past January 1, enter the new year's amount even
    if it has not changed. Left out, it grows with incomes.

    This is a direct input: PolicyEngine cannot derive it from annual income
    data. It defaults to zero.
    """
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=32298#page=1"
    )
