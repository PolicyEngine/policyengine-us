from policyengine_us.model_api import *


class ok_ui_gross_weekly_earnings(Variable):
    """All gross wages payable for a representative claimed week, which
    40 O.S. 2-105 subtracts above $100 and 1-217 compares with the weekly
    benefit amount plus $100. Report the wages payable for the week, whenever
    they are paid. The same weekly figure applies to every claimed week, the
    waiting week included. This is a direct input PolicyEngine cannot derive
    from annual data; it defaults to zero.
    """

    value_type = float
    entity = Person
    label = "Oklahoma UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.OK
    reference = (
        # PDF pages 45, 56
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.pdf#page=45",
        "https://oklahoma.gov/oesc/individuals/unemployment.html",
    )
