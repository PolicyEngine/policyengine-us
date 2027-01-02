from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.aabd._vt_aabd_supplement import (
    vt_aabd_supplement,
)


class vt_aabd_state_administered(Variable):
    value_type = float
    entity = Person
    label = "Vermont state-administered AABD supplement"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.VT
    reference = (
        # PDF pages 2, 27-28, 31
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2700-AABD.pdf#page=2",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2700-AABD.pdf#page=27",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2700-AABD.pdf#page=31",
    )
    documentation = """
    Supplement the state pays to residents of a Level III residential care
    home with limited nursing care (rule 2764.2). Rule 2700: a resident
    eligible for SSI gets the maximum supplement; for a resident ineligible
    for SSI, the department determines eligibility and the amount, which
    under rule 2760 is the combined SSI/AABD level less countable income.
    """

    def formula(person, period, parameters):
        return vt_aabd_supplement(person, period, parameters, state_administered=True)
