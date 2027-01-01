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
    Mark a child whose provider the state pays directly. For a child
    under 13, this can identify whose care an applicant's bill covers.
    For a child aged 13 or older, direct payment applies for a physical
    or psychological condition or court-ordered supervision. The cost
    counts at application but not for the grant.
    """
