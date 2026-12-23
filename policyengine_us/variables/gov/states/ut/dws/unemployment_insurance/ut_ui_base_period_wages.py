from policyengine_us.model_api import *


class ut_ui_base_period_wages(Variable):
    """Direct input of total wages for insured work paid during the standard base period, the first four of the last five completed calendar quarters before the benefit year (Utah Code § 35A-4-201(1)(a)).

    Count wages in the quarter they were paid, whenever earned
    (R994-401-202(2)). For example, quarters that paid $6,000, $2,000, $1,500
    and $500 give $10,000 here and $6,000 in ut_ui_high_quarter_wages. Enter
    standard base period wages even when the alternate base period, the last
    four completed quarters, would qualify the claimant; the alternate base
    period is not modeled.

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
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R994-401-202",
        "https://web.archive.org/web/20260701215305/https://jobs.utah.gov/ui/UIShared/PDFs/BenefitCalculation.pdf#page=1",
    )
