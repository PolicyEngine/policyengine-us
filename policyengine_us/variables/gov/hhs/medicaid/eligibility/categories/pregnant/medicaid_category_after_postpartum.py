from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medicaid_category import (
    MedicaidCategory,
)


class medicaid_category_after_postpartum(Variable):
    value_type = Enum
    possible_values = MedicaidCategory
    default_value = MedicaidCategory.NONE
    entity = Person
    definition_period = YEAR
    label = "Medicaid eligibility group established at postpartum renewal"
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_16",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho21007.pdf#page=5",
    )
    documentation = (
        "Use a verified renewal result where available. Otherwise recheck "
        "ordinary adult pathways using current annual information. A new "
        "pregnancy, a different financial period or a change later in the "
        "year should be entered using monthly category determinations."
    )

    def formula(person, period, parameters):
        covered = parameters(period).gov.hhs.medicaid.eligibility.categories.covered
        paths = {
            "is_ssi_recipient_for_medicaid": MedicaidCategory.SSI_RECIPIENT,
            "is_parent_for_medicaid": MedicaidCategory.PARENT,
            "is_former_foster_youth_for_medicaid": getattr(
                MedicaidCategory, "FORMER_FOSTER_YOUTH", None
            ),
            "is_adult_for_medicaid": MedicaidCategory.ADULT,
            "is_young_adult_for_medicaid": MedicaidCategory.YOUNG_ADULT,
            "is_optional_senior_or_disabled_for_medicaid": MedicaidCategory.SENIOR_OR_DISABLED,
            "is_medically_needy_for_medicaid": MedicaidCategory.MEDICALLY_NEEDY,
            "is_working_disabled_buy_in_for_medicaid": MedicaidCategory.WORKING_DISABLED_BUY_IN,
            "is_medicaid_1115_mec_adult": MedicaidCategory.SECTION_1115_MEC_ADULT,
        }
        paths = {
            name: group
            for name, group in paths.items()
            if name in covered and group is not None
        }
        if not paths:
            return MedicaidCategory.NONE
        return select(
            [person(name, period) for name in paths],
            list(paths.values()),
            default=MedicaidCategory.NONE,
        )
