from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.jsnd.unemployment_insurance._unbounded_weekly_amount import (
    nd_ui_bounded_weekly_amount,
)
from policyengine_us.variables.gov.states.nd.jsnd.unemployment_insurance._wages_used import (
    nd_ui_wages_used,
)


class nd_ui_weekly_benefit_amount(Variable):
    documentation = """
    What the claim pays for a full week: 1/65 of the wages in the two highest
    quarters and half the third highest, with any fraction of a dollar dropped,
    up to the maximum (N.D.C.C. § 52-06-04(1)(b)). The maximum is the one in
    force on the day in unemployment_insurance_benefit_year_start_day, or on
    January 1 if no day is entered. nd_ui says what to enter.

    Most claims use nd_ui_high_quarter_wages, nd_ui_second_high_quarter_wages
    and nd_ui_third_high_quarter_wages. A claimant who falls short of
    nd_ui_meets_requalifying_test loses any wages earned between the end of the
    earlier base period and the earlier filing (§ 52-06-04(2)), so that claim
    uses the three inputs of the same names that end in "after_removal".

    The result is never below the $43 minimum. Below it the law pays nothing,
    which nd_ui_monetarily_eligible checks. So a claimant with no wages left
    still shows $43 here, though nd_ui pays nothing.
    """

    value_type = float
    entity = Person
    label = "North Dakota UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ND
    reference = (
        # PDF pages 7-8
        "https://ndlegis.gov/cencode/t52c06.pdf#page=7",
        "https://www.jobsnd.com/sites/default/files/documents/jsnd-documents/2026%20WBA%20Benefit%20Chart.pdf#page=1",
    )

    def formula(person, period, parameters):
        quarters = nd_ui_wages_used(
            person,
            period,
            "nd_ui_high_quarter_wages",
            "nd_ui_second_high_quarter_wages",
            "nd_ui_third_high_quarter_wages",
        )
        return nd_ui_bounded_weekly_amount(*quarters, person, period, parameters)
