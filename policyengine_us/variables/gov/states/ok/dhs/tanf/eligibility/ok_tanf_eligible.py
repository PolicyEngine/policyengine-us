from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.ok.dhs.tanf.eligibility.ok_tanf_is_assistance_unit_member import (
    _before_birth,
)


class ok_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Oklahoma TANF"
    definition_period = MONTH
    reference = (
        # PDF pages 5-6
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=5",
        # PDF pages 564-565, 567
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=564",
        # OAC 340:10-3-56(a)(1)(A) and (a)(3)(F)
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-56",
        # Dependent child through the birthday month
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2024-perms/24-10%20tanf%20circulation.pdf#page=47",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("ok_tanf_is_assistance_unit_member", period)
        has_member = spm_unit.any(member)
        # The federal demographic test includes part-time secondary students.
        # Oklahoma requires full-time attendance for the extended child age
        # limit, but pregnancy remains an independent qualifying condition.
        year = period.this_year
        age = person("age", year)
        age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        part_time_extension = (
            (age >= age_limit.non_student)
            & person("is_in_secondary_school", year)
            & reported(person, "is_full_time_student", year)
            & ~person("is_full_time_student", year)
            & ~person("is_pregnant", year)
        )
        # Somebody left out for immigration status can't be the child or the
        # pregnant person who qualifies the others.
        citizen_or_qualified = person("is_citizen_or_legal_immigrant", year)
        left_out = person("ok_tanf_left_out_by_age_or_status", period)
        person_demographic_eligible = person(
            "is_person_demographic_tanf_eligible", period
        )
        has_annual_qualification = spm_unit.any(person_demographic_eligible)
        # Use the same start as the assistance unit's age and status test.
        if period.start >= (2023, 7, 1):
            birth_month = person("ok_tanf_birth_month", year)
            known_month = (birth_month >= 1) & (birth_month <= 12)
            person_demographic_eligible = where(
                known_month,
                person("ok_tanf_is_dependent_child", period)
                | person("is_pregnant", year),
                person_demographic_eligible,
            )
            # The monthly child test already applies the attendance rule
            # and honors the pupil's own school requirement entry.
            part_time_extension = part_time_extension & ~known_month
        else:
            # A pregnancy can qualify the parent independently of the baby.
            person_demographic_eligible = person_demographic_eligible & ~_before_birth(
                person, period
            )
        cannot_qualify = part_time_extension | (left_out & ~citizen_or_qualified)
        # OAC 340:10-3-56(a): an outside adult cannot qualify the case,
        # but a child receiving SSI can still qualify a parent.
        outside_adult = person("ok_tanf_adult_outside_case", period) & ~member
        # Under (a)(2)(C)(i) a child can qualify independently of pregnancy.
        child = (age < age_limit.non_student) | (
            (age < age_limit.student)
            & person("is_in_secondary_school", year)
            & person("is_full_time_student", year)
        )
        pregnancy_only = person("is_pregnant", year) & ~child
        has_qualification = spm_unit.any(
            person_demographic_eligible
            & ~cannot_qualify
            & ~outside_adult
            & (member | ~pregnancy_only)
        )
        # A denial belongs only to the reporting unit, even when a birth
        # month supplies a qualification missing from the annual test.
        name = "is_demographic_tanf_eligible"
        entered = reported(spm_unit, name, period)
        unit_eligible = spm_unit(name, period)
        demographic_eligible = where(
            entered,
            unit_eligible & (~has_annual_qualification | has_qualification),
            has_qualification,
        )
        # Only included members can supply citizenship or qualified
        # noncitizen status (OAC 340:10-15-1(a)).
        immigration_eligible = spm_unit.any(member & citizen_or_qualified)
        income_eligible = spm_unit("ok_tanf_income_eligible", period)
        resources_eligible = spm_unit("ok_tanf_resources_eligible", period)

        return (
            has_member
            & demographic_eligible
            & immigration_eligible
            & income_eligible
            & resources_eligible
        )
