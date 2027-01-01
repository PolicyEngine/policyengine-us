from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sd.dss.cca.eligibility.sd_cca_self_care_status import (
    SDCCASelfCareStatus,
)
from policyengine_us.variables.gov.states.sd.dss.cca.eligibility.sd_cca_graduation_expected import (
    SDCCAGraduationExpected,
)
from policyengine_us.variables.household.demographic.person.immigration_status import (
    ImmigrationStatus,
)


class sd_cca_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "South Dakota CCA eligible child"
    definition_period = MONTH
    defined_for = StateCode.SD
    reference = (
        "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=18",
        "https://sdlegislature.gov/Rules/Administrative/67:47:01:03",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sd.dss.cca.eligibility
        age = person("age", period.this_year)
        # ARSD 67:47:01:03(2)-(4), Manual 4.3. Retain the historical
        # disability and enrollment proxies before the 2025 cases.
        year = period.this_year
        incapable = person("is_disabled", year)
        is_in_school = person("is_in_k12_school", year) | person(
            "is_in_secondary_school", year
        )
        if period.start.year >= 2025:
            status = person("sd_cca_self_care_status", year)
            # The general boolean defaults to false, so only a positive
            # answer adds information when the CCA answer is absent.
            incapable = where(
                status == SDCCASelfCareStatus.NOT_STATED,
                incapable | person("is_incapable_of_self_care", year),
                status == SDCCASelfCareStatus.INCAPABLE,
            )
            # Enrollment still proxies expected graduation if unreported.
            graduation = person("sd_cca_graduation_expected", year)
            is_in_school = is_in_school & (graduation != SDCCAGraduationExpected.NO)
        special_status = incapable | person("is_under_court_supervision", year)
        special_needs_age_limit = where(
            is_in_school,
            p.special_needs_student_age_limit,
            p.special_needs_age_limit,
        )
        age_limit = where(special_status, special_needs_age_limit, p.child_age_limit)
        age_eligible = age < age_limit
        # Manual 4.3 allows care through the current certification only.
        if period.start >= (2026, 8, 1):
            continuing = person("sd_cca_care_continues_at_13", period)
            renewal = person.spm_unit("sd_cca_at_redetermination", period)
            age_eligible = age_eligible | (
                continuing & ~renewal & (age < p.continuing_child_age_limit)
            )
        # The child must be a United States citizen or a lawful permanent
        # resident, which is narrower than the federal CCDF immigration test.
        immigration_status = person("immigration_status", period.this_year)
        immigration_eligible = (immigration_status == ImmigrationStatus.CITIZEN) | (
            immigration_status == ImmigrationStatus.LEGAL_PERMANENT_RESIDENT
        )
        # The child needs a reason for care: every caretaker in an approved
        # activity, or the child receives protective services
        # (ARSD 67:47:01:03).
        reason_for_care_eligible = person("sd_cca_reason_for_care_eligible", period)
        return age_eligible & immigration_eligible & reason_for_care_eligible
