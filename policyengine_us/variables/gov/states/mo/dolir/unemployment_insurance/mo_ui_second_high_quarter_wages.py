from policyengine_us.model_api import *


class mo_ui_second_high_quarter_wages(Variable):
    documentation = """
    Covered wages paid in the second-highest quarter of the regular base period
    of the claim being modeled. mo_ui_base_period_wages says which quarters to
    use and which wages to enter or leave out: wages from before an earlier
    claim, assigned federal service, other states' wages, wages already used
    and severance pay.

    If you leave it at zero when there were such wages, the weekly benefit
    amount can be too low, and so can the test for a later benefit year.

    For a claim that continues past January 1, enter the same amount again for
    the new year. Left out, it grows with incomes.

    This is a direct input that PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Missouri UI second-highest quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MO
    reference = "https://revisor.mo.gov/main/OneSection.aspx?section=288.038"
