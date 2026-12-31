from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class medicaid_home_equity_limit_family_exception(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid home equity limit family exception"
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t42/s1396p/#f-2"

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care
        receives_long_term_care = person(
            "receives_medicaid_long_term_care_services", period
        )
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        has_resident_spouse = person.marital_unit.nb_persons() == 2
        qualifying = (
            (person("age", period) < p.home_equity.family_exception.child_age_threshold)
            | person("is_blind", period)
            | person("is_disabled", period)
            | person("is_permanently_and_totally_disabled", period)
            # 42 U.S.C. 1396p(f)(2)(A)(ii)(II) defines the child's disability
            # by cross-reference to section 1614 (the SSI definition).
            | person("is_ssi_disabled", period)
        )
        # Treat related household members as the head's or spouse's children.
        # Parent ids show the owner's own child on any return.
        related = person("is_related_to_head_or_spouse", period) & qualifying
        has_related_child = person.household.sum(related) > related
        has_own_child = linked_child_count(person, period, qualifying) > 0
        return receives_long_term_care & (
            has_resident_spouse
            | (is_head_or_spouse & has_related_child)
            | has_own_child
        )
