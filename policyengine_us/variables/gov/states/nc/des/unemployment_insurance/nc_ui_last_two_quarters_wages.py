from policyengine_us.model_api import *


class nc_ui_last_two_quarters_wages(Variable):
    documentation = """
    Covered wages paid in the last two completed quarters of the base period
    described in nc_ui_base_period_wages, which says which wages to use,
    assigned federal service included. Take nothing out for an earlier North
    Carolina claim or benefit year.

    For a claim that continues past January 1, enter the same amount again for
    the new year. Left out, it grows with incomes, which can change the weekly
    benefit amount.

    This is a direct input PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "North Carolina UI last two base-period quarters' wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.2.html"
    defined_for = StateCode.NC
