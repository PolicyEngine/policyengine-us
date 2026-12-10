from policyengine_us.model_api import *


class ut_ui_gross_weekly_earnings(Variable):
    """Direct input of gross earnings for work performed in one representative claimed week. Enter weekly, not annual, earnings; the model applies this same amount to every claimed week.

    PolicyEngine cannot derive this claim-specific figure from annual data. It
    defaults to zero, so Utah UI remains inert in dataset runs unless supplied.
    """

    value_type = float
    entity = Person
    label = "Utah UI gross weekly earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.UT
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S201_1800010118000101.html",
        "https://jobs.utah.gov/ui/UIShared/PDFs/BenefitCalculation.pdf#page=1",
        "https://jobs.utah.gov/ui/FAQ.html",
    )
