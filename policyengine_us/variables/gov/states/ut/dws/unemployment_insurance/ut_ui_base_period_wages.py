from policyengine_us.model_api import *


class ut_ui_base_period_wages(Variable):
    documentation = """
    Total wages for insured work paid during the standard base period, the
    first four of the last five completed calendar quarters before the benefit
    year (Utah Code § 35A-4-201(1)(a)).

    Count wages in the quarter they were paid, whenever earned
    (R994-401-202(2)). For example, quarters that paid $6,000, $2,000, $1,500
    and $500 give $10,000 here and $6,000 in ut_ui_high_quarter_wages. Enter
    standard base period wages even when the alternate base period, the last
    four completed quarters, would qualify the claimant; the alternate base
    period is not modeled.

    Leave out wages that an earlier claim used to establish eligibility,
    whether or not it paid anything: they "are not available for qualifying
    benefits in any subsequent benefit year" (§ 35A-4-201(1)(b)(ii),
    R994-403-101a(4)). Whether this covers wages used only by a claim that was
    later canceled is not settled. The model's choice is to count them,
    because it reads a canceled claim as leaving no benefit year (see ut_ui).
    This can come up when the earlier claim used the alternate base period, or
    when the new claim starts only three calendar quarters after the quarter
    in which the earlier one started, which 52 weeks can allow.

    On a claim based on federal civilian or qualifying military service, count
    the service assigned to Utah as if it were insured work (5 U.S.C.
    §§ 8502(b) and 8521(b)). ut_ui says which military amount to enter.

    For a claim that continues past January 1, enter the same amount again for
    the new year. Left out, it grows with incomes.

    This is a direct input: PolicyEngine cannot derive this claim-specific
    figure from annual data. It defaults to zero, so Utah UI remains inert in
    dataset runs unless supplied.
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
        "https://adminrules.utah.gov/Rule/2243/51/8245/R994-403",
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R994-401-202",
        "https://web.archive.org/web/20260701215305/https://jobs.utah.gov/ui/UIShared/PDFs/BenefitCalculation.pdf#page=1",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
