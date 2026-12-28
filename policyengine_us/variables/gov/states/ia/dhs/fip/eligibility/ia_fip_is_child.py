from policyengine_us.model_api import *


class ia_fip_is_child(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Iowa FIP dependent-child age and relationship requirements"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = "https://www.legis.iowa.gov/docs/code/239B.1.pdf#page=1"

    def formula(person, period, parameters):
        age = person("ia_fip_age_at_month_start", period)
        married = (
            (person.marital_unit.nb_persons() > 1)
            | person("is_tax_unit_spouse", period.this_year)
            | person("is_separated", period.this_year)
        )
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        student = person("ia_fip_is_full_time_secondary_student", period)
        expects_to_finish = person(
            "ia_fip_expects_to_complete_school_before_19", period
        )
        related = person("is_related_to_head_or_spouse", period.this_year)
        return (
            related
            & ~married
            # An unborn child is not a member of the family.
            & (age >= 0)
            & (
                (age < p.non_student)
                | ((age < p.student) & student & expects_to_finish)
            )
        )
