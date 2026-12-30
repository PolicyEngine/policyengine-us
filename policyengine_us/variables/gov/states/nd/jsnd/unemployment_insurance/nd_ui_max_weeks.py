from policyengine_us.model_api import *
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

    The formula adds a millionth to the ratio, so that rounding does not put a
    total that is exactly at a line between two lengths below it. When the
    highest quarter is above about $8,000, a total a cent below a line can then
    get the longer one. Above $131,072 single precision does not hold every
    cent either.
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
        # In single precision, as the full record is stored, so that the millionth
        # below works the same on either record.
        high_quarter = high_quarter.astype(np.float32)
        base_wages = base_wages.astype(np.float32)
        ratio = np.divide(
            base_wages,
            high_quarter,
            out=np.zeros_like(base_wages),
            where=high_quarter > 0,
        )
        schedule = parameters(
            period
        ).gov.states.nd.jsnd.unemployment_insurance.duration.ratio_thresholds
        # Keep exact decimal statutory boundaries from falling into the lower
        # band because simulation arrays store currency values as floats.
        return schedule.calc(ratio + 1e-6)
