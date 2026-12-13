from policyengine_us.model_api import *


class al_ui_max_weeks(Variable):
    """Multiple of the weekly benefit amount in the Ala. Code § 25-4-74(a)
    maximum benefit amount: 14 when the state's average unemployment rate is
    below 7.0% (the statute's "at or below 6.5 percent" and any rate short of
    a full 0.5 point above it), one more for each completed 0.5 point above
    6.5%, and 20 at 9.5% or more. The multiple sets the dollar maximum; it
    does not limit the number of weeks paid.

    Section 25-4-74(d) uses the average of the three months of the most
    recent third calendar quarter, as published by the Department of
    Workforce, and names no date from which a newly published quarter
    governs. The model reads the rate on January 1 of the simulated year:
    2026 uses July-September 2025 (2.9%) and 2027 uses July-September 2026
    (3.4333%), both 14. The rate series starts in 2026.
    """

    value_type = int
    entity = Person
    label = "Alabama UI maximum full-benefit weeks"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.AL
    reference = "https://alaleg.gov/code-of-alabama?section=25-4-74"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.al.dol.unemployment_insurance.duration
        return p.weeks_by_unemployment_rate.calc(p.unemployment_rate)
