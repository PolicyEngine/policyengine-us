from policyengine_us.model_api import *


class nj_ui_base_weeks(Variable):
    """Number of base-year calendar weeks with remuneration of at least the
    base-week amount in N.J.S.A. 43:21-19(t)(3). A week can count once for
    each employer meeting the threshold. This direct input cannot be derived
    from annual data and defaults to zero.
    """

    value_type = int
    entity = Person
    label = "New Jersey UI base weeks"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NJ
    reference = "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41289?f=templates$fn=document-frameset.htm"
