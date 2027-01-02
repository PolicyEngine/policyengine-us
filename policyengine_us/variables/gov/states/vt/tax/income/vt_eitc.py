from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.credits.earned_income.is_eitc_qualifying_child import (
    federal_full_time_student,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person.is_irs_qualifying_child import (
    fails_child_relationship_test,
)

# The answers that decide whether somebody is a qualifying child, and those
# that decide whether their number counts.
CHILD_ANSWERS = (
    "is_eitc_qualifying_child",
    "is_irs_qualifying_child",
    "is_qualifying_child_dependent",
)
NUMBER_ANSWERS = (
    "eitc_identification_accepted",
    "meets_eitc_identification_requirements",
    "has_ssn_valid_for_work",
)


def left_at_false(person, period, names):
    """Who lacks an entry that somebody else has for one of ``names``.

    Core stores false for them (PolicyEngine/policyengine-core#810). A
    person's own entry of the first name settles the question.
    """
    entered = [reported(person, name, period) for name in names]
    left = np.any([flag.any() & ~flag for flag in entered], axis=0)
    return left & ~entered[0]


def qualifying_children(person, period, parameters):
    qualifies = person("is_eitc_qualifying_child", period)
    left = left_at_false(person, period, CHILD_ANSWERS)
    if left.any():
        # Apply the tests of IRC 152(c) to the person's own facts.
        p = parameters(period).gov.irs.dependent.ineligible_age
        student = federal_full_time_student(person, period)
        age_limit = where(student, p.student, p.non_student)
        meets_age_test = (person("age", period) < age_limit) | person(
            "is_permanently_and_totally_disabled", period
        )
        by_facts = (
            person("is_tax_unit_dependent", period)
            & meets_age_test
            & ~fails_child_relationship_test(person, period)
        )
        qualifies = where(left, by_facts, qualifies)
    # Where somebody else's entry hides the answer, the number counts.
    accepted = person("eitc_identification_accepted", period) | left_at_false(
        person, period, NUMBER_ANSWERS
    )
    return qualifies & accepted


class vt_eitc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Vermont earned income tax credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://tax.vermont.gov/sites/tax/files/documents/IN-112-2022.pdf#page=1"
    )
    defined_for = StateCode.VT

    def formula(tax_unit, period, parameters):
        federal_eitc = tax_unit("eitc", period)
        p = parameters(period).gov.states.vt.tax.income.credits.eitc
        if not p.enhanced_structure.in_effect:
            return federal_eitc * p.match

        person = tax_unit.members
        qualifying = qualifying_children(person, period, parameters)
        other = person("is_child_dependent", period) & ~qualifying
        # A child who is only counted, without a person's age or other facts,
        # keeps the rate for a qualifying child.
        children = max_(
            tax_unit("tax_unit_child_dependents", period) - tax_unit.sum(other),
            tax_unit.sum(qualifying),
        )
        # One return's entered count leaves the others' at zero.
        entered = reported(tax_unit, "eitc_child_count", period)
        count = where(entered, tax_unit("eitc_child_count", period), children)
        return federal_eitc * p.enhanced_structure.rate.calc(count)
