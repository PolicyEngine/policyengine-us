from policyengine_us.model_api import *


class wv_ui_monetarily_eligible(Variable):
    documentation = """
    Whether a claimant meets the base-period wage and quarter tests of W. Va.
    Code § 21A-6-1(5) and, with an earlier benefit year, the § 21A-6-1b test of
    wages earned since that year began (wv_ui_meets_requalifying_test). A
    claimant who fails either one gets no benefits.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for West Virginia Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.WV
    reference = (
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=6",
        "https://code.wvlegislature.gov/21A-6-1B/",
    )

    def formula(person, period, parameters):
        # §21A-6-1(5): not less than $2,200 of wages paid in the base period,
        # and wages earned in more than one quarter of it, or the same test on
        # the alternative base period when the regular one fails. The wage and
        # quarter inputs describe whichever period applies to the claim.
        p = parameters(
            period
        ).gov.states.wv.workforce.unemployment_insurance.eligibility
        base_period_wages = person("wv_ui_base_period_wages", period)
        quarters_with_wages = person("wv_ui_quarters_with_wages", period)
        meets_wages_test = base_period_wages >= p.min_base_period_wages
        meets_quarters_test = quarters_with_wages >= p.min_quarters_with_wages
        # §21A-6-1b: wages since an earlier benefit year began.
        meets_requalifying_test = person("wv_ui_meets_requalifying_test", period)
        return meets_wages_test & meets_quarters_test & meets_requalifying_test
