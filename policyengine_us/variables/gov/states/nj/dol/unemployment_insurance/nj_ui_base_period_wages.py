from policyengine_us.model_api import *


class nj_ui_base_period_wages(Variable):
    """Total wages paid in the standard base year: the first four of the last
    five completed calendar quarters before the benefit year (N.J.S.A.
    43:21-19(c)(1)). Include wages from every employer in those quarters,
    weeks below the base-week amount included: § 43:21-19(u) divides total
    base-year wages by base weeks, and § 43:21-4(e)(4)(B) tests total
    remuneration against the alternative earnings amount. The alternative base
    years of § 43:21-19(c)(1) are not modeled. This direct input cannot be
    derived from annual data and defaults to 0.
    """

    value_type = float
    entity = Person
    label = "New Jersey UI base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NJ
    reference = "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41289?f=templates$fn=document-frameset.htm"
