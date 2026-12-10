from policyengine_us.model_api import *


class ut_ui_base_period_wages(Variable):
    """Direct input of total wages for insured work actually paid during the standard base period, the first four of the last five completed calendar quarters.

    PolicyEngine cannot derive this claim-specific figure from annual data. It
    defaults to zero, so Utah UI remains inert in dataset runs unless supplied.
    """

    value_type = float
    entity = Person
    label = "Utah UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.UT
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S201_1800010118000101.html",
        "https://jobs.utah.gov/ui/UIShared/PDFs/BenefitCalculation.pdf#page=1",
        "https://jobs.utah.gov/ui/FAQ.html",
    )
