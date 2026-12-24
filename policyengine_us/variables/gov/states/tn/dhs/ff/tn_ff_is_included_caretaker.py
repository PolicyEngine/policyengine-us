from policyengine_us.model_api import *


class tn_ff_is_included_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Included Tennessee Families First caretaker for differential grants"
    definition_period = MONTH
    defined_for = StateCode.TN
    reference = (
        "https://www.tn.gov/content/dam/tn/human-services/documents/23.18%20Families%20First%20Authorization%20And%20Case%20Management.pdf#page=2",
        "https://www.tn.gov/content/dam/tn/human-services/documents/23.03%20Families%20First%20Technical%20Eligibility.pdf#page=2",
    )
    documentation = (
        "Supply actual caretaker inclusion when known. Otherwise use identified "
        "parents, or adult relatives by proxy when parent information is missing. "
        "Secondary enrollment proxies for expected graduation before age 19."
    )

    def formula(person, period, parameters):
        year = period.this_year
        age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        student = person("is_in_secondary_school", year)
        adult = person("age", year) >= where(
            student, age_limit.student, age_limit.non_student
        )
        parent = person("is_parent", year) & adult
        # Identify parents before exclusions so an excluded parent does not
        # transfer caretaker status to a different adult in the same unit.
        caretaker = parent | (adult & ~person.spm_unit.any(parent))
        return caretaker & person("is_citizen_or_legal_immigrant", year)
