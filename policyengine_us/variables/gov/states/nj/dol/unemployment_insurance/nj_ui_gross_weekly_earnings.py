from policyengine_us.model_api import *


class nj_ui_gross_weekly_earnings(Variable):
    """Remuneration paid or payable for one representative claimed week under
    N.J.S.A. 43:21-3(b), applied to every week in weeks_unemployed. Enter
    $100.75, for example, rather than adding it to base-period wages alone.
    This direct weekly input cannot be derived from annual data and defaults
    to zero. Claims with different earnings in different weeks are not modeled.
    """

    value_type = float
    entity = Person
    label = "New Jersey UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NJ
    reference = "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41223?f=templates$fn=document-frameset.htm"
