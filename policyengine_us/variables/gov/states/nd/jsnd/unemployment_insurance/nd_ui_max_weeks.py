from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple_as_stored,
)
from policyengine_us.variables.gov.states.nd.jsnd.unemployment_insurance._wages_used import (
    nd_ui_wages_used,
)


class nd_ui_max_weeks(Variable):
    documentation = """
    The most weeks of full benefits: 12 to 26, by the ratio of base-period
    wages to the highest quarter's (N.D.C.C. § 52-06-05). nd_ui caps the
    dollars, not the weeks, so partial payments can run longer.

    A claimant who falls short of nd_ui_meets_requalifying_test loses any wages
    earned between the end of the earlier base period and the earlier filing
    (§ 52-06-04(2)), so that claim uses nd_ui_base_period_wages_after_removal
    and nd_ui_high_quarter_wages_after_removal. The ratio can rise when wages are
    taken out, and so can the weeks.

    The lines between two lengths are exact to the cent. Wages that carry into a
    later year all grow by the same factor, so a claim that rests on the same wages
    and is eligible in both years keeps the same number of weeks.
    """

    value_type = int
    entity = Person
    label = "North Dakota UI maximum benefit weeks"
    definition_period = YEAR
    defined_for = "nd_ui_monetarily_eligible"
    reference = (
        "https://ndlegis.gov/cencode/t52c06.pdf#page=9",
        "https://ndlegis.gov/cencode/t52c06.pdf#page=8",
    )

    def formula(person, period, parameters):
        high_quarter, base_wages = nd_ui_wages_used(
            person, period, "nd_ui_high_quarter_wages", "nd_ui_base_period_wages"
        )
        schedule = parameters(
            period
        ).gov.states.nd.jsnd.unemployment_insurance.duration.ratio_thresholds
        weeks = np.zeros(len(high_quarter))
        for ratio, length in zip(schedule.thresholds, schedule.amounts, strict=True):
            reaches = reaches_multiple_as_stored(base_wages, ratio, high_quarter)
            weeks = where(reaches & (high_quarter > 0), length, weeks)
        return weeks
