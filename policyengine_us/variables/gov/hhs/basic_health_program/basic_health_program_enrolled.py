from policyengine_us.model_api import *


class basic_health_program_enrolled(Variable):
    value_type = bool
    entity = Person
    label = "Basic Health Program enrolled"
    definition_period = YEAR
    reference = (
        "https://www.medicaid.gov/basic-health-program",
        "https://www.ecfr.gov/current/title-45/section-155.305#p-155.305(f)(1)(ii)(B)",
        # The unborn child option and the pregnant woman's own coverage.
        "https://www.medicaid.gov/chip/chip-eligibility-enrollment",
        "https://www.nysenate.gov/legislation/laws/SOS/369-GG",
        "https://healthweb-back.health.ny.gov/regulations/state_plans/chp/docs/2026_chp_state_plan.pdf#page=32",
        "https://www.revisor.mn.gov/statutes/cite/256L.04",
        "https://hcopub.dhs.state.mn.us/epm/2_2_2_1_2.htm",
        "https://www.oregon.gov/oha/HSD/OHP/Tools/Bridge-FAQ-EN.pdf#page=4",
    )
    documentation = (
        "Whether a person eligible for a Basic Health Program is enrolled. A "
        "pregnant person whose only CHIP category is the from-conception-to-"
        "end-of-pregnancy (unborn child) option stays eligible "
        "(is_basic_health_program_eligible), because that CHIP coverage is "
        "the unborn child's, but she is not enrolled while she takes up CHIP: "
        "she has the unborn child's CHIP or the Basic Health Program, not "
        "both. With takes_up_chip_if_eligible false she is enrolled in the "
        "Basic Health Program."
    )
    defined_for = "is_basic_health_program_eligible"

    def formula(person, period, parameters):
        takes_up = person("takes_up_basic_health_program_if_eligible", period)
        # A person whose Marketplace coverage got advance premium tax credit
        # payments was found not eligible for a Basic Health Program by the
        # Exchange (45 CFR 155.305(f)(1)(ii)(B)) and is enrolled in that
        # plan instead.
        marketplace_with_advance_payments = person(
            "aca_advance_ptc_paid_on_eligible_estimate", period
        )
        # CMS lists "Uninsured" as a condition of the unborn child option. New
        # York's Essential Plan is for a person who "is not eligible for ...
        # the child health insurance plan" (Social Services Law 369-gg(3)(b)),
        # and its unborn child option is for "uninsured pregnant consumers"
        # (2026 CHIP state plan). Minnesota: "Individuals eligible for
        # medical assistance under chapter 256B are not eligible for
        # MinnesotaCare" (256L.04, subd. 14). Oregon: pregnant adults
        # "continue to be eligible for OHP Plus (Medicaid), even if they have
        # higher incomes" (OHP Bridge FAQ). These put her on the pregnancy
        # side by default, so she is not counted in both programs.
        chip_category = person("chip_category", period)
        unborn_child_only = chip_category == chip_category.possible_values.PREGNANT_FCEP
        on_unborn_child_chip = unborn_child_only & person(
            "takes_up_chip_if_eligible", period
        )
        return takes_up & ~marketplace_with_advance_payments & ~on_unborn_child_chip
