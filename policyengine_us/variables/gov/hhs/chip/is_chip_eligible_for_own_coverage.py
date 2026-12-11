from policyengine_us.model_api import *


class is_chip_eligible_for_own_coverage(Variable):
    value_type = bool
    entity = Person
    label = "CHIP eligible for their own coverage"
    definition_period = YEAR
    documentation = (
        "Whether the person is eligible for CHIP coverage of their own. The "
        "from-conception-to-end-of-pregnancy (FCEP) option covers the unborn "
        "child, not the pregnant person, so eligibility under it is left out. "
        "The model records that eligibility on the pregnant person because it "
        "has no unborn-child entity. When the pregnant person reports no other "
        "coverage, the model shows the unborn child's CHIP and her premium tax "
        "credit as both available, as CMS SHO #14-002 allows where a state "
        "does not limit unborn-child CHIP on the woman's other creditable "
        "coverage. A reported Marketplace plan turns the unborn child option "
        "off (has_chip_disqualifying_health_coverage), so after enrollment "
        "she has one or the other. Limits individual states set are not "
        "modeled."
    )
    reference = (
        # CMS SHO #14-002: because unborn child coverage covers the unborn
        # child, "such coverage does not result in the pregnant woman's
        # ineligibility for an APTC for enrollment in a QHP".
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho-14-002.pdf#page=5",
        "https://www.law.cornell.edu/cfr/text/42/457.10",
    )

    def formula(person, period, parameters):
        # Start from is_chip_eligible so a supplied value still applies.
        chip_category = person("chip_category", period)
        unborn_child_only = chip_category == chip_category.possible_values.PREGNANT_FCEP
        return person("is_chip_eligible", period) & ~unborn_child_only
