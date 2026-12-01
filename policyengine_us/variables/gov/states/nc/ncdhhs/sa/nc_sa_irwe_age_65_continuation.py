from policyengine_us.model_api import *


class nc_sa_irwe_age_65_continuation(Variable):
    value_type = bool
    entity = Person
    label = "Met the age-65 continuation rule for North Carolina SA work expenses"
    definition_period = MONTH
    defined_for = StateCode.NC
    documentation = (
        "Whether the person is 65 or older in the modeled month and SSA records "
        "show that they received SSI or RSDI as a disabled person in the month "
        "immediately before turning 65. Report this fact for each modeled month "
        "in which the person meets both conditions."
    )
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/Special-Assistance-Manual-Rev-June-2026.pdf#page=186"

    def formula(person, period, parameters):
        return person.empty_array()
