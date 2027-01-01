from policyengine_us.model_api import *


class de_tanf_is_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Delaware TANF dependent child"
    definition_period = MONTH
    defined_for = StateCode.DE
    # PDF pages 37-38 of the first source
    reference = (
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/3000.pdf#page=37",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/06/Delaware-TANF-State-Plan-2023-2026.pdf#page=6",
    )
    documentation = (
        "A person under 18, or an 18-year-old in secondary school, who is not a "
        "parent or married and who lives with someone else who is not a child. "
        "A minor parent is recognized through own_children_in_household or "
        "through the child's parent ids. It decides whose wages are left out "
        "and, for SSI recipients, also whether their other income and the child "
        "support they receive count. It stays true for a student who fails "
        "de_tanf_meets_student_rule: that student isn't in the assistance unit "
        "(DSSM 3028.1), and the wages don't count either."
    )

    def formula(person, period, parameters):
        limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        student = person("is_in_secondary_school", period.this_year)
        age_limit = where(student, limit.student, limit.non_student)
        is_parent = person("is_parent", period.this_year)
        is_married = person.marital_unit.nb_persons() == 2
        is_child = (
            (person("age_in_month", period) < age_limit) & ~is_parent & ~is_married
        )
        # A minor who lives alone or only with other minors depends on nobody
        # in the unit.
        return is_child & person.spm_unit.any(~is_child)
