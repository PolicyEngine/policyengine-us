from policyengine_us.model_api import *


class or_tanf_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Oregon TANF dependent child"
    documentation = (
        "Whether the person is under 18, or is 18 and attends secondary school "
        "full time, and is not married or is separated. For an 18-year-old, "
        "enter both is_in_secondary_school and is_full_time_student. The "
        "model does not check emancipation, the caretaker relative, the "
        "minor parent provisions or who is in the filing group."
    )
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-001-0000"
    )
    defined_for = StateCode.OR

    def formula(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        full_time_secondary_student = person("is_in_secondary_school", year) & person(
            "is_full_time_student", year
        )
        age_limit = where(full_time_secondary_student, p.student, p.non_student)
        meets_age_test = person("age_in_month", period) < age_limit
        # The marital unit is the marriage as entered. Tax roles don't matter:
        # a married minor can still be somebody's tax dependent.
        is_married = person.marital_unit.nb_persons() == 2
        return meets_age_test & (~is_married | person("is_separated", year))
