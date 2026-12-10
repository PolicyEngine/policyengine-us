from policyengine_us.model_api import *


class ut_ui_second_high_quarter_wages(Variable):
    """Direct input of wages paid in the second-highest quarter of the standard base period. This input documents quarterly wage distribution but is not used by Utah formulas because the quarters-with-wages input supplies the agency-only two-quarter test.

    PolicyEngine cannot derive this claim-specific figure from annual data. It
    defaults to zero, so Utah UI remains inert in dataset runs unless supplied.
    """

    value_type = float
    entity = Person
    label = "Utah UI second high quarter wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.UT
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S201_1800010118000101.html",
        "https://jobs.utah.gov/ui/UIShared/PDFs/BenefitCalculation.pdf#page=1",
        "https://jobs.utah.gov/ui/FAQ.html",
    )
