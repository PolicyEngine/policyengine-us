from policyengine_us.model_api import *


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
            & (age < age_limit.student)
            & person("is_in_secondary_school", year)
            & ~person("is_full_time_student", year)
            & ~person("is_pregnant", year)
        )
        # Somebody left out for immigration status can't be the child or the
        # pregnant person who qualifies the others.
        citizen_or_qualified = person("is_citizen_or_legal_immigrant", year)
        left_out = person("ok_tanf_left_out_by_age_or_status", period)
        cannot_qualify = part_time_extension | (left_out & ~citizen_or_qualified)
        person_demographic_eligible = person(
            "is_person_demographic_tanf_eligible", period
        )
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
        # Preserve a unit input when no person qualifies under the federal test.
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period) & (
            ~spm_unit.any(person_demographic_eligible) | has_qualification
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
