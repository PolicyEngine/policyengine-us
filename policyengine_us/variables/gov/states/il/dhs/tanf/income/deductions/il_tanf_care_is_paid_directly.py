from policyengine_us.model_api import *


class il_tanf_care_is_paid_directly(Variable):
    value_type = bool
    entity = Person
    label = "Illinois TANF pays this person's care provider directly"
    definition_period = MONTH
    default_value = False
    defined_for = StateCode.IL
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-112.143",
        "https://www.dhs.state.il.us/page.aspx?item=15234",
    )
    documentation = """
    Mark a child aged 13 or older whose provider the state pays directly
    because of a physical or psychological condition or court-ordered
    supervision. The cost counts at application but not for the grant.
    """
