from policyengine_us.model_api import *


class ok_ui_high_quarter_taxable_wages(Variable):
    """Taxable wages in the highest-taxable-wage quarter of Oklahoma's
    standard base period, used to compute WBA under 40 O.S. 2-104(A). This is a
    direct input PolicyEngine cannot derive from annual data; it defaults to
    zero. For example, if the high quarter has $14,000 and all is taxable,
    enter $14,000 here and in ok_ui_high_quarter_wages.
    """

    value_type = float
    entity = Person
    label = "Oklahoma UI high-quarter taxable wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.OK
    reference = (
        # PDF pages 25, 55
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.pdf#page=25",
    )
