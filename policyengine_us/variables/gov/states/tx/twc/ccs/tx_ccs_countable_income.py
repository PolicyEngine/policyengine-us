from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_school_attendance import (
    TXCCSSchoolAttendance,
)
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_teen_parent_applicant import (
    ccs_parent_indices,
)


class tx_ccs_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "Texas Child Care Services countable income"
    reference = (
        "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=28",
        "https://www.twc.texas.gov/sites/default/files/ogc/docs/fr-809-ch-rev-12-12-twc.pdf#page=21",
    )
    unit = USD
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.tx.twc.ccs.income
        person = spm_unit.members
        year = period.this_year

        age = person("age", year)
        school = person("tx_ccs_school_attendance", period)
        exclude_student_income = (
            (age >= p.student_income_exclusion.minimum_age)
            & (age <= p.student_income_exclusion.maximum_age)
            & (school != TXCCSSchoolAttendance.NONE)
            & is_household_child(person, year)
        )
        teen_applicant = person("tx_ccs_teen_parent_applicant", period)
        count_member_income = where(
            person.spm_unit.any(teen_applicant), teen_applicant, ~exclude_student_income
        )
        income = add(person, period, p.sources)
        return spm_unit.sum(where(count_member_income, income, 0))


def is_household_child(person, year):
    child = person("is_child", year) | person("is_tax_unit_dependent", year)
    if has_input_for_period(person.simulation, "is_tax_unit_dependent", year):
        return child
    # A linked child in their parent's tax unit can be inferred as the
    # spouse under the generic age heuristic. Parentage rules out that role.
    first, second = ccs_parent_indices(person, year)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    head = person("is_tax_unit_head", year)
    has_parent_head = ((first >= 0) & (tax_unit[first] == tax_unit) & head[first]) | (
        (second >= 0) & (tax_unit[second] == tax_unit) & head[second]
    )
    role = person("tax_unit_role_input", year)
    inferred_spouse = (role == role.possible_values.UNSPECIFIED) & person(
        "is_tax_unit_spouse", year
    )
    return child | (has_parent_head & inferred_spouse)
