from policyengine_us.model_api import *


class nc_tanf_qualifying_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.NC
    label = "Child meeting the North Carolina Work First age and school rules"
    reference = (
        "https://www.ncdhhs.gov/efs-wf-06-2025a2/open#page=12",
        "https://policies.ncdhhs.gov/wp-content/uploads/wf-114_1-2-2024.pdf#page=45",
    )

    def formula(person, period, parameters):
        limit = parameters(period).gov.states.nc.ncdhhs.tanf.eligibility.age_limit
        year = period.this_year
        age = person("age", year)
        last = person("nc_tanf_timely_graduation_month", year)
        attending = person("is_in_secondary_school", year)
        # State Plan non-financial rule 1 includes the graduation month.
        timely = (period.start.month <= last) & (last <= MONTHS_IN_YEAR)
        return (age < limit) | ((age == limit) & attending & timely)
