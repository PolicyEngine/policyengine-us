from policyengine_us.model_api import *


class nm_works_qualifying_pregnancy(Variable):
    value_type = bool
    entity = Person
    label = "Meets the New Mexico Works pregnancy-only conditions"
    definition_period = MONTH
    defined_for = StateCode.NM
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0400.html"

    def formula_2024_07_01(person, period, parameters):
        minimum_month = parameters(
            period
        ).gov.states.nm.hca.nm_works.eligibility.minimum_pregnancy_month
        pregnancy_month = person("current_pregnancy_month", period)
        return (
            person("is_pregnant", period.this_year)
            & (pregnancy_month >= minimum_month)
            & person("nm_works_pregnancy_medically_verified", period)
            & person("nm_works_unborn_child_eligible", period)
        )
