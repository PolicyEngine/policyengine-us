from policyengine_us.model_api import *


class chip_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "CHIP enrolled"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/chapter-7/subchapter-XXI",
        "https://www.ecfr.gov/current/title-45/section-155.305#p-155.305(f)(1)(ii)(B)",
        # The unborn child option and the pregnant woman's own coverage.
        "https://www.medicaid.gov/chip/chip-eligibility-enrollment",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho-14-002.pdf#page=5",
        "https://www.hhs.texas.gov/handbooks/texas-works-handbook/d-1210-health-insurance",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=15834.",
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.662",
    )
    documentation = (
        "Whether a CHIP-eligible person is enrolled. A pregnant person whose "
        "only CHIP category is the from-conception-to-end-of-pregnancy "
        "(unborn child) option is not enrolled when she is a Marketplace "
        "enrollee and her tax unit takes up Marketplace coverage with a "
        "positive federal premium tax credit or state Marketplace premium "
        "subsidy: she has the unborn child's CHIP or a subsidized Marketplace "
        "plan, not both. With no credit or subsidy she has no such choice and "
        "keeps the unborn child's CHIP, and enrolls_in_aca_marketplace does "
        "not count her as buying a full-price plan. With "
        "takes_up_aca_if_eligible false she has the unborn child's CHIP and "
        "no credit."
    )
    defined_for = "is_chip_eligible"

    def formula(person, period, parameters):
        takes_up = person("takes_up_chip_if_eligible", period)
        # A person whose Marketplace coverage got advance premium tax credit
        # payments was found not eligible for CHIP by the Exchange (45 CFR
        # 155.305(f)(1)(ii)(B)) and is enrolled in that plan instead.
        marketplace_with_advance_payments = person(
            "aca_advance_ptc_paid_on_eligible_estimate", period
        )
        # The unborn child option does not bar the pregnant woman's premium
        # tax credit (CMS SHO #14-002), which "effectively gives pregnant
        # women who are eligible for APTC for enrollment in a QHP a choice
        # of CHIP coverage for the child she is expecting or APTC for QHP
        # coverage for herself". CMS lists "Uninsured" as a condition of the
        # option, and Texas (Texas Works Handbook D-1210), California (WIC
        # 15834) and Missouri (RSMo 208.662.2) do not cover the unborn child
        # while she has other health coverage. Reported coverage already
        # turns the option off (gov.hhs.chip.disqualifying_health_coverage).
        # The same rule is applied here to the Marketplace enrollment the
        # model assumes, in every state: a state that allows both together
        # is not modeled. It is applied at enrollment, not in
        # is_chip_fcep_eligible_person, because Marketplace enrollment reads
        # CHIP eligibility. The letter describes a choice between CHIP for
        # the unborn child and the credit, so the rule applies only when her
        # tax unit gets a positive federal credit or state premium subsidy.
        # A woman with neither has no such choice and keeps the unborn
        # child's CHIP (enrolls_in_aca_marketplace does not count her as
        # buying a full-price plan).
        chip_category = person("chip_category", period)
        unborn_child_only = chip_category == chip_category.possible_values.PREGNANT_FCEP
        could_be_on_marketplace_plan = (
            unborn_child_only
            & person("is_aca_marketplace_enrollee", period)
            & person.tax_unit("effective_takes_up_aca", period)
        )
        if not could_be_on_marketplace_plan.any():
            return takes_up & ~marketplace_with_advance_payments
        on_subsidized_marketplace_plan = could_be_on_marketplace_plan & person.tax_unit(
            "has_marketplace_premium_subsidy", period
        )
        return (
            takes_up
            & ~marketplace_with_advance_payments
            & ~on_subsidized_marketplace_plan
        )
