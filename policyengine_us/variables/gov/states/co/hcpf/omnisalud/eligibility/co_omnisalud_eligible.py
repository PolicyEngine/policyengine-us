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
        "https://connectforhealthco.com/get-started/omnisalud/",
        "https://coloradoimmigrant.org/wp-content/uploads/2024/03/Eng.-OmniSalud-Guide-2024.pdf",
    ]
    documentation = """
    Colorado OmniSalud provides marketplace coverage with premium subsidies
    to individuals who are ineligible for Health First Colorado (Medicaid),
    CHP+, or federal ACA subsidies due to their immigration status.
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
        # Medicaid, CHP+ and other qualifying coverage take priority for
        # adults whose lawful status bars the federal credit.
        check_coverage = eligible & barred
        if not check_coverage.any():
            return eligible
        coverage = parameters(period).gov.aca.ineligible_coverage
        return eligible & ~(check_coverage & (add(person, period, coverage) > 0))
