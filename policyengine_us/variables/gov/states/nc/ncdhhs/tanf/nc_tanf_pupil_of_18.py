from policyengine_us.model_api import *


class nc_tanf_pupil_of_18(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.NC
    label = "North Carolina Work First pupil aged 18 treated as a child"
    reference = "https://www.ncdhhs.gov/efs-wf-06-2025a2/open#page=12"

    def formula_1997(person, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.tanf
        # Paid pupils also need an earnings exclusion in the support budget.
        return (
            (person("age", period) == p.eligibility.age_limit)
            & person("is_in_secondary_school", period)
            & person("nc_tanf_expected_to_graduate_by_19", period)
            & (add(person, period, p.income.earned) == 0)
        )
