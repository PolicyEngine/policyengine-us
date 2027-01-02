from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.hcpf.omnisalud.eligibility.co_omnisalud_immigration_status_eligible import (
    lawful_status_without_credit,
)


class co_omnisalud_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Colorado OmniSalud"
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = [
        "https://leg.colorado.gov/sites/default/files/2020a_215_signed.pdf#page=5",
        "https://connectforhealthco.com/get-started/omnisalud/",
        "https://coloradoimmigrant.org/wp-content/uploads/2024/03/Eng.-OmniSalud-Guide-2024.pdf",
    ]
    documentation = """
    Under C.R.S. 10-16-1203(12)(c), eligibility for the federal premium tax
    credit, Medicaid, Medicare or CHP+ precludes OmniSalud assistance.
    An employer offer alone does not exclude an applicant. The model checks
    public coverage for DACA recipients and people whose lawful status bars
    the credit. For the latter, it also checks existing coverage and the
    Medicaid work requirement.
    """

    def formula(person, period, parameters):
        p = parameters(period).gov.states.co.hcpf.omnisalud.eligibility

        # Program must be in effect
        in_effect = p.in_effect

        immigration_eligible = person(
            "co_omnisalud_immigration_status_eligible", period
        )

        # Must meet income requirements for financial assistance
        income_eligible = person("co_omnisalud_income_eligible", period)

        # Places go first to people who had one the year before. Refugees and
        # others with the federal credit until then had none, so theirs must be
        # entered.
        place = person("co_omnisalud_place", period)
        places = place.possible_values
        status = person("immigration_status", period)
        statuses = status.possible_values
        barred = lawful_status_without_credit(person, period, parameters)
        must_enter = (
            barred
            & (status != statuses.NONIMMIGRANT)
            & (status != statuses.ASYLUM_APPLICANT)
        )
        has_place = (place == places.HAS_PLACE) | (
            (place == places.NOT_STATED) & ~must_enter
        )

        eligible = in_effect & immigration_eligible & income_eligible & has_place
        # Colorado's public coverage exclusions also apply to DACA recipients
        # covered under the original state rule.
        state_daca = (status == statuses.DACA) & p.covers_daca
        check_coverage = eligible & (barred | state_daca)
        if not check_coverage.any():
            return eligible
        public_coverage = add(person, period, p.other_coverage) > 0
        eligible = eligible & ~(check_coverage & public_coverage)
        if not (eligible & barred).any():
            return eligible
        other_exclusions = person(
            "has_qualifying_non_marketplace_health_coverage_at_interview", period
        ) | person("is_medicaid_ineligible_due_to_work_requirement", period)
        return eligible & ~(barred & other_exclusions)
