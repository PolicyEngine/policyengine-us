from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._ssi import receives_ssi


class hi_tanf_work_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Hawaii TANF work-eligible individual"
    definition_period = MONTH
    # PDF pages 5-7
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=5"
    )
    defined_for = StateCode.HI
    documentation = (
        "Adults under 65 without a disability, SSI or SSDI. For the other "
        "groups, such as certified caregivers and single parents of an infant "
        "under six months, enter hi_tanf_work_exempt."
    )

    def formula(person, period, parameters):
        return computed_work_eligibility(person, period)


def computed_work_eligibility(person, period):
    adult = (
        (person("age_in_month", period) >= 18)
        & ~person("hi_tanf_child_eligible", period)
    ) | person("hi_tanf_independent_minor_parent", period)
    return adult & adult_work_eligibility(person, period)


def adult_work_eligibility(person, period):
    return (
        person("hi_tanf_unit_member", period)
        & (person("age_in_month", period) < 65)
        & ~person("hi_tanf_work_exempt", period)
        & ~person("is_disabled", period.this_year)
        & ~receives_ssi(person, period)
        & ~(person("social_security_disability", period) > 0)
    )
