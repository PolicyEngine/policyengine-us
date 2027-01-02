from policyengine_us.model_api import *


def lawful_status_without_credit(person, period, parameters):
    """Whether a lawful status keeps a person out of the federal credit.

    Undocumented people, asylum applicants without lawful presence and
    DACA recipients before 2025 have rules of their own in this program.
    """
    p = parameters(period).gov.states.co.hcpf.omnisalud.eligibility
    status = person("immigration_status", period)
    names = status.possible_values
    applicant = status == names.ASYLUM_APPLICANT
    own_rule = (
        (status == names.UNDOCUMENTED)
        | person("is_asylum_applicant_without_lawful_presence", period)
        | (
            applicant
            & ~person("has_asylum_application_employment_authorization", period)
        )
        | ((status == names.DACA) & p.covers_daca)
    )
    return ~own_rule & ~person("is_aca_ptc_immigration_status_eligible", period)


class co_omnisalud_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Has eligible immigration status for Colorado OmniSalud"
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = (
        "https://connectforhealthco.com/new-customers/omnisalud/",
        # Public Law 119-21 section 71301, PDF pages 251-252
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=251",
        "https://connectforhealthco.com/get-started/omnisalud/",
        "https://coloradoimmigrant.org/wp-content/uploads/2024/03/Eng.-OmniSalud-Guide-2024.pdf#page=1",
    )
    documentation = """
    Colorado OmniSalud covers immigrants who are NOT eligible for federal
    ACA subsidies due to their immigration status. This includes:
    - Undocumented immigrants (adults only starting 2025)
    - ASYLUM_APPLICANT without lawful presence, on the same terms
    - DACA recipients before 2025 and eligible DACA adults from 2026
    - Adults whose lawful status bars the credit under Public Law 119-21
      section 71301 from 2027, including refugees and asylees

    Starting 2025, undocumented children and pregnant individuals move to
    Health First Colorado (Medicaid).
    """

    def formula(person, period, parameters):
        p = parameters(period).gov.states.co.hcpf.omnisalud.eligibility
        immigration_status = person("immigration_status", period)
        age = person("age", period)
        is_pregnant = person("is_pregnant", period)

        # Check if undocumented, or an asylum applicant without lawful presence
        undocumented = (
            immigration_status == immigration_status.possible_values.UNDOCUMENTED
        ) | person("is_asylum_applicant_without_lawful_presence", period)

        # Check if DACA (covered before 2025)
        is_daca = immigration_status == immigration_status.possible_values.DACA

        # Children and pregnant individuals move to Health First Colorado in 2025
        is_child = age <= p.child_max_age

        # Determine if person's status is covered by OmniSalud
        # Undocumented adults are always covered
        # Undocumented children covered before 2025 (parameter controls this)
        # Undocumented pregnant covered before 2025
        # DACA covered before 2025 (parameter controls this)
        undocumented_child_covered = (
            undocumented & is_child & p.covers_undocumented_children
        )
        undocumented_pregnant_covered = (
            undocumented & is_pregnant & p.covers_undocumented_children
        )
        status_barred = lawful_status_without_credit(person, period, parameters)
        adult_covered = (undocumented | status_barred) & ~is_child & ~is_pregnant
        daca_covered = is_daca & p.covers_daca

        return (
            adult_covered
            | undocumented_child_covered
            | undocumented_pregnant_covered
            | daca_covered
        )
