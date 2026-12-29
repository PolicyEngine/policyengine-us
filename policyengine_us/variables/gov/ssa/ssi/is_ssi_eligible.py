from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_abd_status,
    ssi_age_reached,
)


class is_ssi_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Is SSI eligible person"  # without income test
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1382#c_1",
        "https://www.ecfr.gov/current/title-20/section-416.120#p-416.120(c)(4)",
        "https://www.ecfr.gov/current/title-20/section-416.211",
    )

    def formula(person, period, parameters):
        abd_person = ssi_abd_status(person, period.this_year) & ssi_age_reached(
            person, period, parameters
        )
        meets_resource_test = person("meets_ssi_resource_test", period)
        is_qualified_noncitizen = person("is_ssi_qualified_noncitizen", period)
        immigration_status = person("immigration_status", period)
        is_citizen = immigration_status == immigration_status.possible_values.CITIZEN
        meets_immigration_status = is_qualified_noncitizen | is_citizen

        institutional_exclusion = person(
            "ssi_public_institution_exclusion_applies", period
        )
        return (
            abd_person
            & meets_resource_test
            & meets_immigration_status
            & ~institutional_exclusion
        )
