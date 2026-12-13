from policyengine_us.model_api import *


class ok_ui_high_quarter_wages(Variable):
    """Total wages in the highest-total-wage quarter of Oklahoma's standard
    base period, used by the 40 O.S. 2-207(A)(2) one-and-one-half test. This is
    a direct input PolicyEngine cannot derive from annual data; it defaults to
    zero. Do not substitute the highest quarter of taxable wages.
    """

    value_type = float
    entity = Person
    label = "Oklahoma UI high-quarter total wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.OK
    reference = (
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.pdf#page=63",
    )
