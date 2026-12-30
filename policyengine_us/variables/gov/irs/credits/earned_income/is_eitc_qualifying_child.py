from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.is_irs_qualifying_child import (
    fails_child_relationship_test,
)
from policyengine_us.variables.household.demographic.person.is_qualifying_child_dependent import (
    meets_qualifying_child_age_test,
)


class is_eitc_qualifying_child(Variable):
    value_type = bool
    entity = Person
    label = "Is an EITC qualifying child before the identification requirement"
    documentation = """
    IRC 32(c)(3)(A) applies IRC 152(c) without the dependency transfer
    under IRC 152(e). A qualifying child must live with the filer for
    more than half the year, including applicable exceptions. The taxpayer
    identification number requirement of IRC 32(c)(3)(D) is applied by each
    credit, because some states accept an ITIN where the federal credit
    requires a Social Security number.
    """
    definition_period = YEAR
    reference = (
        # IRC 32(c)(3)(A) applies the IRC 152(c) qualifying-child definition.
        "https://uscode.house.gov/us/usc/t26/s32/#c-3-A",
        # IRC 152(c)(2) is the relationship test.
        "https://uscode.house.gov/us/usc/t26/s152/#c-2",
        # IRC 152(c)(3)(B) waives the age test for permanently and totally disabled individuals.
        "https://uscode.house.gov/us/usc/t26/s152/#c-3-B",
    )

    def formula(person, period, parameters):
        resident = person("eitc_child_lived_with_taxpayer_more_than_half_year", period)
        child = person("is_irs_qualifying_child", period)
        released = person("eitc_dependency_claim_released", period)
        if not released.any():
            return resident & child
        age_or_disability = meets_qualifying_child_age_test(
            person, period, parameters
        ) | person("is_permanently_and_totally_disabled", period)
        released_child = (
            released
            & ~person("is_tax_unit_head_or_spouse", period)
            & ~fails_child_relationship_test(person, period)
            & age_or_disability
        )
        return resident & (child | released_child)
