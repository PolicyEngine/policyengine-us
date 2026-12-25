from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class ar_tea_qualifying_child(Variable):
    value_type = bool
    entity = Person
    label = "Arkansas TEA qualifying child"
    definition_period = MONTH
    defined_for = StateCode.AR
    reference = (
        # 20 CAR §§ 502-403 and 502-404, PDF pages 61-63.
        "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=61",
        "https://humanservices.arkansas.gov/wp-content/uploads/TEA_MANUAL-10.1.24.pdf#page=43",
    )

    def formula_1997_07_01(person, period, parameters):
        age_limit = parameters(period).gov.states.ar.dhs.tea.eligibility.child_age_limit
        age = person("monthly_age", period)
        age_eligible = (age >= 0) & (age < age_limit)

        parent_1, parent_2 = co_resident_parent_indices(person, period.this_year)
        lives_with_parent = (parent_1 >= 0) | (parent_2 >= 0)
        # Use relationship to the head or spouse as a proxy for an adult
        # caretaker relative when the situation does not name a resident parent.
        lives_with_related_adult = person(
            "is_related_to_head_or_spouse", period.this_year
        ) & person.household.any(age >= age_limit)
        receives_ssi = person("ssi", period) > 0
        return (
            age_eligible
            & (lives_with_parent | lives_with_related_adult)
            & ~receives_ssi
        )
