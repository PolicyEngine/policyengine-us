from policyengine_us.model_api import *
from policyengine_us.tools.social_security.stage1_gate import projection_on
from policyengine_us.tools.social_security.data_year_projection import (
    grow_from_data_year,
)


class social_security_retirement_grown(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Social Security retirement benefit grown from its data year"
    unit = USD
    documentation = (
        "Annual retirement benefit before the COLA, across-the-board and "
        "payable-share levers. The data-year amount grows with the average "
        "monthly retired-worker benefit from the December before the data "
        "year to the December before the scoring year. SSA supplies actuals "
        "and CBO supplies projections. In the data year the amount stands. "
        "The formula returns zero where the switch is off or the record "
        "does not grow."
    )
    reference = (
        "https://www.ssa.gov/policy/docs/statcomps/supplement/2026/5a.html#table5.a1",
        "https://www.cbo.gov/system/files/2026-02/51308-2026-02-socialsecurity.pdf#page=3",
    )

    def formula(person, period, parameters):
        if not projection_on(parameters, period):
            return np.zeros(person.count)
        return grow_from_data_year(person, period, parameters)
