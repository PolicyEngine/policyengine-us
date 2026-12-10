from policyengine_us.model_api import *
from policyengine_us.tools.social_security.data_year_projection import (
    grow_from_data_year,
)


class social_security_retirement_grown(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Social Security retirement benefit grown from its data year by the average retired-worker benefit"
    unit = USD
    documentation = (
        "Annual retirement benefit before COLA, across-the-board and "
        "payable-share levers, for a record the data-year projection does "
        "not project: the data-year amount times the average monthly "
        "retired-worker benefit on December 31 of the year before the "
        "scoring year over that on December 31 of the year before the data "
        "year (SSA's actual averages where published, then CBO's February "
        "2026 baseline projection). The amount in a data year equal to the "
        "scoring year. Zero for every other record, and unless "
        "gov.simulation.project_reported_social_security_retirement is true. "
        "Neither a dataset nor a household situation may store it."
    )
    reference = (
        "https://www.ssa.gov/policy/docs/statcomps/supplement/2026/5a.html#table5.a1",
        "https://www.cbo.gov/system/files/2026-02/51308-2026-02-socialsecurity.pdf#page=3",
    )

    def formula(person, period, parameters):
        if not parameters(
            period
        ).gov.simulation.project_reported_social_security_retirement:
            return np.zeros(person.count)
        return grow_from_data_year(person, period)
