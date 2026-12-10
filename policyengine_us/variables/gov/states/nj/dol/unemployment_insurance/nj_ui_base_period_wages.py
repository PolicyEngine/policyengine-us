from policyengine_us.model_api import *


class nj_ui_base_period_wages(Variable):
    """Wages paid in the standard base year: the first four of the last five
    completed calendar quarters before the benefit year (N.J.S.A.
    43:21-19(c)(1)). Enter the total from those four quarters. This direct
    input cannot be derived from annual data and defaults to zero.
    """

    value_type = float
    entity = Person
    label = "New Jersey UI base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NJ
    reference = "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41289?f=templates$fn=document-frameset.htm"
