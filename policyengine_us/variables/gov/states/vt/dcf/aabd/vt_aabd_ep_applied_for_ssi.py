from policyengine_us.model_api import *


class vt_aabd_ep_applied_for_ssi(Variable):
    value_type = bool
    entity = Person
    label = "Has applied for SSI/AABD for Vermont Essential Person eligibility"
    definition_period = MONTH
    defined_for = StateCode.VT
    # Rule 2780(B), PDF pages 35-36
    reference = "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2700-AABD.pdf#page=35"
    documentation = """
    Whether the applicant has already applied, including a denied application.
    Use annual SSI take-up as a proxy when application status is unknown.
    """

    def formula(person, period, parameters):
        return person("takes_up_ssi_if_eligible", period.this_year)
