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
        "has no unborn-child entity. CMS SHO #14-002 gives a pregnant woman "
        "eligible for the premium tax credit a choice of CHIP for the child "
        "she is expecting or the credit for a Marketplace plan for herself, "
        "and the model gives her one or the other. She stays eligible for "
        "both (is_chip_eligible and is_aca_ptc_eligible are true). When she "
        "is a Marketplace enrollee and her tax unit takes up Marketplace "
        "coverage with a positive premium tax credit or state premium "
        "subsidy, chip_enrolled is false and her chip amount is zero; with "
        "takes_up_aca_if_eligible false she has the unborn child's CHIP and "
        "no credit. With no credit or subsidy there is no choice to make: she "
        "keeps the unborn child's CHIP and is not charged for a full-price "
        "Marketplace plan. The same holds for a Basic Health Program: she "
        "stays eligible, and basic_health_program_enrolled is false while she "
        "takes up CHIP. A reported Marketplace plan or other coverage turns "
        "the unborn child option off (has_chip_disqualifying_health_coverage). "
        "The rule is applied in every state; a state that allows unborn-child "
        "CHIP beside a Marketplace plan is not modeled."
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
