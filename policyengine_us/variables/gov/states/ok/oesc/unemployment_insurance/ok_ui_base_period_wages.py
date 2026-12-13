from policyengine_us.model_api import *


class ok_ui_base_period_wages(Variable):
    """Total wages for insured work paid in Oklahoma's standard base period:
    the first four of the last five completed calendar quarters before the
    benefit year (40 O.S. 1-201(4)). Used in the 40 O.S. 2-207 monetary
    tests and the 2-106(3) limit on total benefits. Use total wages,
    including amounts above the taxable wage base. For example, enter
    $36,000 here when $28,200 of $36,000 is taxable. This is a direct input
    PolicyEngine cannot derive from annual data; it defaults to zero.
    """

    value_type = float
    entity = Person
    label = "Oklahoma UI base-period total wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.OK
    reference = (
        # PDF pages 21, 46, 57-58, 63
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.pdf#page=21",
    )
