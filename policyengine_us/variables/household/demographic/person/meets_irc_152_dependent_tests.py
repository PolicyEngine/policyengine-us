from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
)
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    meets_qualifying_relative_tests,
)


def passes_irc_152_tests(person, period, parameters):
    qualifies = person(
        "is_irs_qualifying_child", period
    ) | meets_qualifying_relative_tests(person, period, parameters)
    # At 19 to 23 a full-time student has no income limit. Without an
    # answer of the person's own, nobody can tell, and they count.
    ages = parameters(period).gov.irs.dependent.ineligible_age
    age = person("age", period)
    answers = entered_values(person, "is_full_time_student", period)
    unanswered = (
        person.filled_array(False)
        if answers is None
        else np.array([answer is None for answer in answers])
    )
    maybe_student = (age >= ages.non_student) & (age < ages.student) & unanswered
    # is_disabled is wider than permanent and total disability.
    maybe_disabled = person("is_disabled", period) & ~person(
        "is_permanently_and_totally_disabled", period
    )
    return qualifies | maybe_student | maybe_disabled


class meets_irc_152_dependent_tests(Variable):
    value_type = bool
    entity = Person
    label = "Claimed dependent who passes the tests of IRC 152"
    documentation = """
    From 2025, count qualifying children and qualifying relatives. Keep claimed
    dependents aged 19 to 23 with an unanswered student question and those
    reporting disability without confirmed permanent and total disability.
    Before 2025, count all claimed dependents.
    """
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = "https://www.law.cornell.edu/uscode/text/26/152"

    def formula(person, period, parameters):
        # The state laws that this rests on were read as in force for 2025
        # and later. Earlier years keep every claimed dependent.
        if period.start.year < 2025:
            return person.filled_array(True)
        return passes_irc_152_tests(person, period, parameters)
