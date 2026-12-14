from policyengine_us.model_api import *


class mt_tanf_eligible_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible child for Montana TANF based on demographics"
    reference = "https://rules.mt.gov/gateway/ruleno.asp?RN=37.78.103"
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.dhs.tanf.age_threshold
        year = period.this_year
        age = person("monthly_age", period)
        # A child can file separately. Use an older related head or spouse
        # in the same SPM unit as a proxy for that child's caretaker.
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        caretaker_age = person.spm_unit.max(where(head_or_spouse, age, 0))
        has_caretaker = (age < caretaker_age) & person(
            "is_related_to_head_or_spouse", year
        )
        separate_filer = has_caretaker & (person.tax_unit.nb_persons() == 1)
        # A minor parent can default to a tax dependent because only adults
        # are inferred as tax heads, even when the parent lives alone with a child.
        independent_parent = person("is_parent", year) & ~has_caretaker
        dependent = separate_filer | (
            person("is_tax_unit_dependent", year) & ~independent_parent
        )

        attendance = person("mt_tanf_school_attendance", period)
        status = attendance.possible_values
        # Use secondary enrollment as a proxy for qualifying equivalent
        # training outside K-12. The full-time flag defaults to K-12 or college.
        in_k12 = person("is_in_k12_school", year)
        secondary_or_equivalent = where(
            attendance == status.USE_ANNUAL,
            person("is_in_secondary_school", year)
            & (~in_k12 | person("is_full_time_student", year)),
            attendance == status.FULL_TIME_HIGH_SCHOOL,
        )
        age_limit = where(secondary_or_equivalent, p.student_dependent, p.minor_child)

        return dependent & (age < age_limit)
