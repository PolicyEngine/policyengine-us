from policyengine_us.model_api import max_
from policyengine_us.variables.gov.states.ne.dhhs.aabd.ne_aabd_living_arrangement import (
    NEAABDLivingArrangement,
)


def uses_essential_person_budget(person, period):
    return (
        (person("ne_aabd_approved_essential_person_count", period) > 0)
        & (
            person("ne_aabd_living_arrangement", period)
            == NEAABDLivingArrangement.INDEPENDENT
        )
        & ~person("ne_aabd_couple_rate_applies", period)
    )


def all_co_residents_are_approved(person, period):
    approved_count = person("ne_aabd_approved_essential_person_count", period)
    return (approved_count > 0) & (approved_count == person.household.nb_persons() - 1)


def meets_essential_person_resource_test(person, period, parameters):
    p = parameters(period).gov.states.ne.dhhs.aabd.essential_person_resource_limit
    count = person("ne_aabd_approved_essential_person_count", period)
    resource_limit = p.two + p.additional_person * max_(0, count - 1)
    resources = person("ne_aabd_essential_person_budget_resources", period)
    return ~uses_essential_person_budget(person, period) | (resources <= resource_limit)
