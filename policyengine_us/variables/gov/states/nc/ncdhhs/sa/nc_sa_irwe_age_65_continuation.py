from policyengine_us.model_api import *


class nc_sa_irwe_age_65_continuation(Variable):
    value_type = bool
    entity = Person
    label = "Met the age-65 continuation rule for North Carolina SA work expenses"
    definition_period = MONTH
    defined_for = StateCode.NC
    documentation = (
        "Whether the person is 65 or older in the modeled month and received SSI, "
        "or aid under an earlier state plan, as a disabled or blind person in the "
        "month before turning 65. Receiving only Social Security disability "
        "benefits in that month doesn't count. Report this fact for each modeled "
        "month in which the person meets both conditions."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1382a#b_4",
        # Paragraphs (c)(6) and (c)(8)
        "https://www.law.cornell.edu/cfr/text/20/416.1112",
        "https://policies.ncdhhs.gov/wp-content/uploads/Special-Assistance-Manual-Rev-June-2026.pdf#page=186",
    )

    def formula(person, period, parameters):
        return person.empty_array()
