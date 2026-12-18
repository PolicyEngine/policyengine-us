from policyengine_us.model_api import *


class ok_ui_base_period_taxable_wages(Variable):
    """Taxable wages paid in Oklahoma's standard base period, the first four
    of the last five completed calendar quarters before the benefit year
    (40 O.S. 1-201(4)), for the 40 O.S. 2-207 monetary tests. Taxable wages
    are the wages subject to Oklahoma UI tax, which stop at each calendar
    year's taxable wage base. For example, a claimant whose base period is
    calendar 2025 and who was paid $36,000 by one employer that year had
    $28,200 of taxable wages, the 2025 base: enter $28,200 here and $36,000
    in ok_ui_base_period_wages. This is a direct input PolicyEngine cannot
    derive from annual data; it defaults to zero.
    """

    value_type = float
    entity = Person
    label = "Oklahoma UI base-period taxable wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.OK
    reference = (
        # PDF pages 21, 25, 63
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.pdf#page=21",
    )
