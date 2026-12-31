from policyengine_us.model_api import *


class is_ssi_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Is SSI eligible person"  # without income test
    definition_period = MONTH
    reference = "https://www.ecfr.gov/current/title-20/section-416.211"

    def formula(person, period, parameters):
        abd_person = person("is_ssi_aged_blind_disabled", period)
        meets_resource_test = person("meets_ssi_resource_test", period)
        is_qualified_noncitizen = person("is_ssi_qualified_noncitizen", period)
        immigration_status = person("immigration_status", period)
        is_citizen = immigration_status == immigration_status.possible_values.CITIZEN
        meets_immigration_status = is_qualified_noncitizen | is_citizen
        # 42 U.S.C. 1382(f): no eligibility for a month spent entirely
        # outside the United States.
        outside_us = person("ssi_outside_us_full_month", period) & ~person(
            "ssi_absence_from_us_exception_applies", period
        )

        institutional_exclusion = person(
            "ssi_public_institution_exclusion_applies", period
        )
        return (
            abd_person
            & meets_resource_test
            & meets_immigration_status
            & ~institutional_exclusion
            & ~outside_us
        )
