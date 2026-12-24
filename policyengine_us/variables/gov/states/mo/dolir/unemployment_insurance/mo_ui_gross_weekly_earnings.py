from policyengine_us.model_api import *


class mo_ui_gross_weekly_earnings(Variable):
    documentation = """
    Gross wages for a representative week of partial unemployment. The model
    uses the same amount in every claimed week.

    For a claim that continues past January 1, enter the new year's amount even
    if it has not changed. Left out, it grows with incomes.

    This is a direct input that PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Missouri UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MO
    reference = "https://revisor.mo.gov/main/OneSection.aspx?bid=33834&section=288.060"
