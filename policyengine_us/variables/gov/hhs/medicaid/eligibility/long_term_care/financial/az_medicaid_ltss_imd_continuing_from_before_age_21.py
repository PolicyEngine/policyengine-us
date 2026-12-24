from policyengine_us.model_api import *


class az_medicaid_ltss_imd_continuing_from_before_age_21(Variable):
    value_type = bool
    entity = Person
    label = (
        "Arizona ALTCS age-21 IMD inpatient psychiatric continuation from before age 21"
    )
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a 21-year-old Arizona ALTCS applicant was receiving "
        "qualifying inpatient psychiatric services in an Institution for Mental "
        "Diseases (IMD) immediately before turning age 21 and continues to "
        "require those services, extending Medicaid IMD coverage until the "
        "individual no longer requires those services or attains age 22, "
        "whichever is earlier, under 42 U.S.C. § 1396d(h)(1)(C) and AHCCCS "
        "ACOM Policy 109 p. 3. During temporary acute hospitalization, callers "
        "must set BOTH medicaid_ltss_is_temporary_hospitalization_from_imd=True "
        "and az_medicaid_ltss_imd_continuing_from_before_age_21=True. "
        "Resets to False in unspecified months."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396d.htm",
        "https://www.azahcccs.gov/Shared/Downloads/ACOM/PolicyFiles/100/109InstitutionMentalDisease15DayLimit.pdf#page=3",
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=bool)
