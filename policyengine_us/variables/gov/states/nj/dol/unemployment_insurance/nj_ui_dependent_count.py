from policyengine_us.model_api import *


class nj_ui_dependent_count(Variable):
    """Direct count of dependents allowed by N.J.S.A. 43:21-3(c)(2)(B), capped
    at three: an unemployed spouse, or unemployed unmarried children under 19,
    full-time students under 22, and adult disabled children whose disability
    began before 22. Enter zero for the second claimant when both spouses claim,
    because the statute permits only one dependency award. PolicyEngine cannot
    establish unemployment, marital status, disability onset, or which spouse
    claims the award from annual household structure, so this direct input
    defaults to zero.
    """

    value_type = int
    entity = Person
    label = "New Jersey UI qualifying dependent count"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NJ
    reference = "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41223?f=templates$fn=document-frameset.htm"
