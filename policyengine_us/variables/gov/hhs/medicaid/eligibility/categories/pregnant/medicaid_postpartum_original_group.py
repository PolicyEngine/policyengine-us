from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medicaid_category import (
    MedicaidCategory,
)


class medicaid_postpartum_original_group(Variable):
    value_type = Enum
    possible_values = MedicaidCategory
    default_value = MedicaidCategory.NONE
    entity = Person
    definition_period = YEAR
    label = "Original Medicaid group for this postpartum episode"
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_5",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho21007.pdf#page=3",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho21007.pdf#page=18",
    )
    documentation = (
        "Report verified full Medicaid during this pregnancy, including an "
        "approved retroactive award. Exclude CHIP, presumptive eligibility alone, "
        "moves and intervening terminations. For another group the proxy "
        "requires reported pregnancy, enrollment and category in the same "
        "state in the prior year. Override for a different episode."
    )

    def formula(person, period, parameters):
        pregnancy = person("medicaid_pregnancy_group_at_delivery", period)
        conditions = [pregnancy]
        groups = [MedicaidCategory.PREGNANT]
        prior = period.last_year
        if all(
            has_input_for_period(person.simulation, name, prior)
            for name in (
                "medicaid_category",
                "medicaid_enrolled",
                "state_code",
                "is_pregnant",
            )
        ) and has_input_for_period(person.simulation, "state_code", period):
            previous = person("medicaid_category", prior)
            same = person.household("state_code", prior) == person.household(
                "state_code", period
            )
            continuing = (
                same & person("medicaid_enrolled", prior) & person("is_pregnant", prior)
            )
            for group in MedicaidCategory:
                if group in (
                    MedicaidCategory.PREGNANT,
                    MedicaidCategory.NONE,
                    MedicaidCategory.OPTIONAL_TARGETED_CHILD,
                ):
                    continue
                conditions.append(continuing & (previous == group))
                groups.append(group)
        return select(conditions, groups, default=MedicaidCategory.NONE)
