from policyengine_us.model_api import *


class is_ca_medicaid_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Passes California's state-funded Medi-Cal immigration test"
    definition_period = YEAR
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?sectionNum=14005.185.&lawCode=WIC",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?sectionNum=14007.8.&lawCode=WIC",
        "https://www.ebudget.ca.gov/2015-16/pdf/Revised/BudgetSummary/HealthandHumanServices.pdf#page=1",
        "https://smcgov.org/media/63316/download#page=2",
        "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/medi-cal/general/postpartum.html",
    )
    documentation = """
    California Welfare and Institutions Code Section 14007.8 provides
    state-funded Medi-Cal to individuals without satisfactory immigration
    status based on age brackets. The formula applies the schedule in
    eligible_regardless_of_immigration_status to undocumented residents
    and to people with an ASYLUM_APPLICANT status who are not lawfully
    present. Already enrolled visa holders and asylum applicants also
    follow the age schedule and pregnancy route, with continued coverage
    from 2026. The model applies the schedule in eligible_with_daca to DACA recipients and the one
    in eligible_with_tps to TPS holders. The model applies the historical
    eligibility route for permanent residence under color of law (PRUCOL)
    to DACA recipients at every age from 2015, its first year. It applies
    that route separately from the Section 14007.8 age schedule. The 2015
    start rests on earlier statewide PRUCOL policy and later guidance
    naming DACA. This variable is YEAR-defined and reads each schedule at
    January 1. So the expansion to children that starts May 1, 2016
    applies in the model from 2017, and the expansion to ages 50 and over
    that starts May 1, 2022 applies from 2023.

    On April 1, 2022, California extended postpartum coverage for people
    eligible for pregnancy or postpartum care regardless of immigration
    status. For periods starting on or after that date, the pregnancy
    route includes the Medicaid postpartum period only for people with
    qualifying Medi-Cal coverage during pregnancy, including retroactive
    eligibility. Earlier periods use current pregnancy alone. Calendar-year
    inputs first reflect the extension in 2023, missing April through
    December 2022.

    Starting January 1, 2026, new enrollments for adults 19+ are frozen
    for certain statuses (undocumented residents, visa holders and asylum applicants), but:
    - Existing enrollees retain coverage (continuous coverage)
      when receives_medicaid or ca_medi_cal_already_enrolled says so
    - DACA/TPS holders are NOT affected by the freeze
    - Refugees and asylees who lose federal eligibility after October 2026
      fail this state-funded immigration test (see the note in
      ca_state_funded_immigration_statuses.yaml)
    """
    defined_for = StateCode.CA

    def formula(person, period, parameters):
        pregnant = person("is_pregnant", period)
        return _meets_immigration_test(person, period, parameters, pregnant)

    def formula_2022_04_01(person, period, parameters):
        pregnancy_group = person("is_pregnant_for_medicaid_nfc", period)
        covered = person("ca_medi_cal_pregnancy_coverage", period)
        pregnant = person("is_pregnant", period)
        pregnancy_eligible = pregnant | (pregnancy_group & covered)
        return _meets_immigration_test(person, period, parameters, pregnancy_eligible)


def _meets_immigration_test(person, period, parameters, pregnancy_eligible):
    p = parameters(period).gov.states.ca.chhs
    immigration_status = person("immigration_status", period)
    immigration_status_str = immigration_status.decode_to_str()

    # Check if person has a CA state-funded eligible immigration status
    is_ca_state_funded_status = np.isin(
        immigration_status_str, p.ca_state_funded_immigration_statuses
    )

    age = person("age", period)
    # Undocumented residents and asylum applicants without lawful presence
    # follow the Section 14007.8 age schedule, DACA recipients a schedule
    # that covers every age, and TPS holders their own. The formula names
    # each status it covers: a status added to
    # ca_state_funded_immigration_statuses gets false until this formula
    # names it and gives it a schedule.
    statuses = immigration_status.possible_values
    # The survey answer stays until a released dataset sets
    # ca_medi_cal_already_enrolled. Without either, nothing in the data says
    # who had Medi-Cal before the freeze.
    current_medicaid_coverage = (
        person("receives_medicaid", period)
        | person("ca_medi_cal_already_enrolled", period)
        | person("has_medicaid_health_coverage_at_interview", period)
    )
    continuing = current_medicaid_coverage & (
        (immigration_status == statuses.NONIMMIGRANT)
        | (immigration_status == statuses.ASYLUM_APPLICANT)
    )
    section_14007_8 = (
        (immigration_status == statuses.UNDOCUMENTED)
        | person("is_asylum_applicant_without_lawful_presence", period)
        | continuing
    )
    daca = immigration_status == statuses.DACA
    tps = immigration_status == statuses.TPS
    status_eligible = is_ca_state_funded_status & (section_14007_8 | daca | tps)
    age_eligible = select(
        [section_14007_8, daca, tps],
        [
            p.eligible_regardless_of_immigration_status.calc(age),
            p.eligible_with_daca.calc(age),
            p.eligible_with_tps.calc(age),
        ],
        default=False,
    )
    # The pregnancy route includes postpartum care from April 1, 2022.
    standard_eligible = age_eligible | pregnancy_eligible

    # Enrollment freeze logic (effective January 1, 2026)
    if p.medi_cal_enrollment_freeze.in_effect:
        # Check if person's status is affected by the freeze
        is_freeze_affected = np.isin(
            immigration_status_str,
            p.medi_cal_enrollment_freeze.affected_statuses,
        )
        # Freeze-affected statuses qualify through age or
        # pregnancy or continuous coverage (already enrolled).
        # Not freeze-affected (DACA, TPS): always eligible. The freeze
        #   names neither status.
        return status_eligible & where(
            is_freeze_affected,
            standard_eligible | current_medicaid_coverage,
            True,
        )

    return status_eligible & standard_eligible
