from policyengine_us.model_api import *


class ok_ui_gross_weekly_earnings(Variable):
    """All gross wages payable for work performed during a representative
    claimed week, as 40 O.S. 2-105 requires. The same weekly figure applies to
    every claimed week. This is a direct input PolicyEngine cannot derive from
    annual data; it defaults to zero.
    """

    value_type = float
    entity = Person
    label = "Oklahoma UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.OK
    reference = "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.rtf"
