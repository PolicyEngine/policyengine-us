from policyengine_us.model_api import *


class ri_ui_court_appointed_ward(Variable):
    value_type = bool
    entity = Person
    label = "Court-appointed ward of the Rhode Island UI claimant"
    definition_period = YEAR
    default_value = False
    documentation = """
    Enter true for a child under 18 if a court appointed the claimant as
    guardian. This is needed only when both parent IDs are entered and name
    other people. A relative raising a child without a court appointment
    should leave this blank.
    """
    reference = "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-6.htm"
