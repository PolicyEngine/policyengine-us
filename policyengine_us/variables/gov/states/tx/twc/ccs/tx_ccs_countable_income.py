from policyengine_us.model_api import *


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
        attends_school = (
            person("is_full_time_student", year)
            | person("is_in_secondary_school", year)
            | person("is_part_time_college_student", year)
        )
        is_household_child = person("is_child", year) | person(
            "is_tax_unit_dependent", year
        )
        # Teen parents applying for child care have countable income.
        exclude_student_income = (
            (age >= p.student_income_exclusion.minimum_age)
            & (age <= p.student_income_exclusion.maximum_age)
            & attends_school
            & is_household_child
            & ~person("is_parent", year)
        )
        income = add(person, period, p.sources)
        return spm_unit.sum(where(exclude_student_income, 0, income))
