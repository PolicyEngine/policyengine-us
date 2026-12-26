from policyengine_us.model_api import *


class de_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Delaware TANF assistance unit member"
    documentation = (
        "False for a person who gets SSI, and for a child of 18 who doesn't meet "
        "the student rule. A person of 18 stays in as a parent, a spouse or a "
        "woman whose baby is due, and also when nobody in the family is at least "
        "12 years older. A parent is recognized through own_children_in_household "
        "or through the child's parent ids, so enter one of them for a parent of "
        "18 who lives with an older relative. Everybody else in the family counts "
        "as a member, even a grown child of 19 or older."
    )
    definition_period = MONTH
    default_value = True
    defined_for = StateCode.DE
    # DSSM 3028.1 and 3028.2
    reference = (
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/3000.pdf#page=38",
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/3000.pdf#page=39",
    )

    # The first modeled grant is for October 2011. Before that month, everybody
    # counts as a member, so that a run for 2011 can read the earlier months.
    def formula_2011_10(person, period, parameters):
        # DSSM 3028.1: a member must be "otherwise eligible", and SSI recipients
        # aren't. Reported receipt counts too, for people whose SSI the model
        # puts at zero.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        # DSSM 3028.1 includes siblings under 18. DSSM 3027.1 adds a full-time
        # student of 18 who will graduate before 19.
        limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        age = person("age_in_month", period)
        student = person("is_in_secondary_school", period.this_year) & person(
            "de_tanf_meets_student_rule", period
        )
        is_18 = (age >= limit.non_student) & (age < limit.student)
        # DSSM 3028.1 and 3028.2 include the child's parents, a parent's spouse
        # and a woman whose baby is due.
        parent_or_spouse = person("is_parent", period.this_year) | (
            person.marital_unit.nb_persons() == 2
        )
        p = parameters(period).gov.states.de.dhss.tanf.eligibility
        due_soon = person("is_pregnant", period.this_year) & (
            person("current_pregnancy_month", period) >= p.pregnancy_month
        )
        grown_child = is_18 & ~student & ~parent_or_spouse & ~due_soon
        # Without somebody old enough to be the parent, the 18-year-old can be
        # the other parent of a young couple, or the caretaker relative (DSSM
        # 3028.2). The gap of 12 years stands in for a relationship that wasn't
        # entered. It isn't a rule of the manual.
        has_older_relative = person.spm_unit.max(age) - age >= 12
        return ~receives_ssi & ~(grown_child & has_older_relative)
