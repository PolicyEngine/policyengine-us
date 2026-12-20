from policyengine_us.model_api import *


class wv_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for West Virginia Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.WV
    reference = (
        "https://www.wvlegislature.gov/Bill_Text_HTML/2024_SESSIONS/RS/bills/sb841%20sub1%20enr.pdf#page=6",
    )

    def formula(person, period, parameters):
        # §21A-6-1(5): base period wages of not less than $2,200, earned in
        # more than one quarter of the base period, or the same test on the
        # alternative base period when the regular one fails. The wage and
        # quarter inputs describe whichever period applies to the claim.
        p = parameters(
            period
        ).gov.states.wv.workforce.unemployment_insurance.eligibility
        base_period_wages = person("wv_ui_base_period_wages", period)
        quarters_with_wages = person("wv_ui_quarters_with_wages", period)
        meets_wages_test = base_period_wages >= p.min_base_period_wages
        meets_quarters_test = quarters_with_wages >= p.min_quarters_with_wages
        return meets_wages_test & meets_quarters_test
