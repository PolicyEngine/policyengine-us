from policyengine_us.model_api import *


class meets_snap_general_work_requirements(Variable):
    value_type = bool
    entity = Person
    label = "Person is eligible for SNAP benefits via general work requirements"
    definition_period = MONTH
    documentation = (
        "Working 30 or more hours weekly, or earning weekly at least the "
        "federal minimum wage times 30 hours, is an exemption from SNAP work "
        "registration under 7 CFR 273.7(b)(1)(vii) "
        "(is_snap_work_registration_exempt_employed), not an affirmative "
        "requirement. Non-exempt registrants remain eligible unless they "
        "affirmatively fail to comply without good cause (refuse suitable "
        "employment, employment and training noncompliance, or voluntary "
        "quit/reduction under 7 CFR 273.7(j)). Because those 'without good "
        "cause' noncompliance events are not observable in survey data, the "
        "baseline assumes registration compliance; the "
        "is_snap_work_registration_noncompliant hook can be set true to "
        "model sanctions under 7 CFR 273.7(f)(1)-(2). Work program "
        "participation under 7 CFR 273.7(a)(1)(ii) is affirmative "
        "compliance and overrides the noncompliance hook."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.7#p-273.7(a)(1)",
        "https://www.ecfr.gov/current/title-7/section-273.7#p-273.7(b)(1)",
        "https://www.ecfr.gov/current/title-7/section-273.7#p-273.7(f)(1)",
        "https://www.ecfr.gov/current/title-7/section-273.24#p-273.24(c)(2)",
        "https://www.ecfr.gov/current/title-7/section-273.7#p-273.7(j)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.usda.snap.work_requirements.general
        age = person("age_in_month", period)
        # Exemptions under 7 CFR 273.7(b)(1):
        # Under 16 or 60 years of age or older are exempted
        worked_exempted_age = p.age_threshold.exempted.calc(age)
        # Unable to work due to a physical or mental limitation. 7 CFR
        # 273.7(b)(1)(ii) leaves the unfitness determination to the State
        # agency; 7 CFR 273.24(c)(2)(i) treats receipt of temporary or
        # permanent disability benefits as establishing unfitness, applied
        # here by analogy, so the USDA receipt-based definition also exempts.
        is_disabled = person("is_disabled", period) | person(
            "is_usda_disabled", period.this_year
        )
        # Taking care of a child under six or an incapacitated person
        is_dependent = person("is_tax_unit_dependent", period)
        is_child = age < p.age_threshold.caring_dependent_child
        has_child = person.spm_unit.any(is_dependent & is_child)
        has_incapacitated_person = person.spm_unit.any(
            person("is_incapable_of_self_care", period)
        )
        # Working at least 30 hours a week or earning at least the federal
        # minimum wage times 30 hours, under 7 CFR 273.7(b)(1)(vii).
        is_working = person("is_snap_work_registration_exempt_employed", period)
        exempted = (
            worked_exempted_age
            | is_disabled
            | has_child
            | has_incapacitated_person
            | is_working
        )
        # Non-exempt registrants comply by participating in, or otherwise
        # complying with, a work program under 7 CFR 273.7(a)(1). Absent
        # an affirmative noncompliance determination (unobservable in
        # survey data), registrants are assumed compliant.
        compliant = person("is_snap_work_program_participant", period) | ~person(
            "is_snap_work_registration_noncompliant", period
        )
        return exempted | compliant
