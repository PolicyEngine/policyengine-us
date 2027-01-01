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
        # A loss from another source cannot make a paid pupil unpaid.
        paid = np.zeros(person.count, dtype=bool)
        for source in p.income.earned:
            paid |= person(source, period) > 0
        return (
            (person("age", period) == p.eligibility.age_limit)
            & person("is_in_secondary_school", period)
            & person("nc_tanf_expected_to_graduate_by_19", period)
            & ~paid
        )
