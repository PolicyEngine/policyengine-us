from policyengine_us.model_api import *


class nd_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "North Dakota UI maximum benefit weeks"
    definition_period = YEAR
    defined_for = "nd_ui_monetarily_eligible"
    reference = ("https://ndlegis.gov/cencode/t52c06.pdf#page=9",)

    def formula(person, period, parameters):
        high_quarter = person("nd_ui_high_quarter_wages", period)
        base_wages = person("nd_ui_base_period_wages", period)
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
