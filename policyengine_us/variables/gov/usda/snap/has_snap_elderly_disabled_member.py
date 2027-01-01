from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


class has_snap_elderly_disabled_member(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Has an elderly or disabled SNAP unit member"
    documentation = (
        "Whether the SNAP unit includes an elderly or disabled member. "
        "7 CFR 271.2 defines an elderly or disabled member as a member of "
        "a household; ineligible and nonhousehold members are excluded "
        "from the household, so they do not confer household-wide elderly "
        "or disabled status."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-271.2",
        "https://www.ecfr.gov/current/title-7/section-273.1",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        threshold = parameters(period).gov.usda.elderly_age_threshold
        elderly = where(
            reported(person, "is_usda_elderly", period.this_year),
            person("is_usda_elderly", period.this_year),
            each_age_in_month(person, period) >= threshold,
        )
        disabled = person("is_usda_disabled", period.this_year)
        excluded = person("is_snap_excluded_member", period)
        return spm_unit.any((elderly | disabled) & ~excluded)
