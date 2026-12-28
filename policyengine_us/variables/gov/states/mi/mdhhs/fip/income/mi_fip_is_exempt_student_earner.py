from policyengine_us.model_api import *


class mi_fip_is_exempt_student_earner(Variable):
    value_type = bool
    entity = Person
    label = "Student whose earnings Michigan FIP excludes"
    documentation = (
        "Under 18, attending elementary, middle or high school, and living "
        "with someone who provides care or supervision. As in SNAP, an adult "
        "in the same SPM unit stands in for the caregiver."
    )
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        # PDF pages 2-3
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/501.pdf#page=2",
        "https://www.michigan.gov/-/media/Project/Websites/mdhhs/Folder1/Folder33/TANF_State_Plan_2017.pdf#page=6",
    )

    # January 2017 is the date of the earliest plan that states the rule.
    def formula_2017(person, period, parameters):
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        year = period.this_year
        age = person("age", year)
        # The exclusion runs through the month of the 18th birthday.
        birth_month = person("social_security_birth_month", year)
        turning = (age >= p.non_student) & (age < p.non_student + 1)
        under_age = (age < p.non_student) | (
            turning & (period.start.month <= birth_month)
        )
        # The same reports of high school as the dependent child age rule
        # (mi_fip_meets_dependent_child_age_limit), or the K-12 flag.
        attends_high_school = person("is_in_secondary_school", year) & person(
            "is_full_time_student", year
        )
        attends = (
            person("is_in_k12_school", year)
            | attends_high_school
            | person("mi_fip_reported_qualifying_school_attendance", period)
        )
        # The student turning 18 is not their own caregiver.
        adult = (age >= p.non_student) & ~under_age
        has_caregiver = person.spm_unit.any(adult) | person(
            "mi_fip_reported_caregiver", period
        )
        return under_age & attends & has_caregiver
