from policyengine_us.model_api import *


class ri_ui_second_high_quarter_wages(Variable):
    documentation = """
    Wages paid in the base-period quarter with the second-highest wages. Leave
    out any quarter already used to set up an earlier valid claim (R.I. Gen.
    Laws § 28-42-3(3)). ri_ui_base_period_wages says which wages to enter,
    including federal service and wages transferred from other states. This is
    a direct input that PolicyEngine cannot derive from annual data.
    Leave blank if unknown. Any negative value means unreported. Enter zero
    only if all wages were paid in one quarter.
    """

    value_type = float
    entity = Person
    label = "Rhode Island UI second high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.RI
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-42/28-42-3.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-11.htm",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
    )
