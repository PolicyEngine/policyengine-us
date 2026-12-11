from policyengine_us.model_api import *


class ga_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Georgia TANF assistance unit member"
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1205/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1305/",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        # Section 1205 keeps out of the unit anyone who receives SSI and
        # anyone who does not meet the citizenship requirement. Section 1305
        # keeps out a dependent child past the age limit.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        meets_citizenship = person("is_citizen_or_legal_immigrant", period.this_year)
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        meets_age = person("is_person_demographic_tanf_eligible", period)
        return ~receives_ssi & meets_citizenship & ~(is_dependent & ~meets_age)
