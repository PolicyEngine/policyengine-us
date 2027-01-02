from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.adc.eligibility._pregnancy import (
    outside_unborn_unit,
)


class ne_adc_gross_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nebraska ADC gross earnings after exclusions"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=68-1726",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_468.pdf/223#page=27",
    )
    defined_for = StateCode.NE

    def formula(spm_unit, period, parameters):
        return _unit_earnings(spm_unit, period, parameters, False)

    def formula_2015_09_01(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        p = parameters(period).gov.states.ne.dhhs.adc.income
        in_school = person("is_in_secondary_school", year) | person(
            "is_full_time_student", year
        )
        student = in_school & (
            person("age", year) <= p.student_earnings_exclusion_age_limit
        )
        return _unit_earnings(spm_unit, period, parameters, student)


def _unit_earnings(spm_unit, period, parameters, student):
    person = spm_unit.members
    # A parent excluded for immigration status still contributes earnings.
    excluded_parent = (
        person("ne_adc_caretaker", period.this_year)
        & ~person("is_citizen_or_legal_immigrant", period.this_year)
        & (person("ssi", period) <= 0)
    )
    # 468 NAC 2-007.01 and 2-007.10, first full month after August 29, 2022.
    if period.start >= (2022, 9, 1):
        excluded_parent = excluded_parent & ~nonparent_grandparent(person, period)
    counts = person("ne_adc_unit_member", period) | excluded_parent
    if period.start >= (2015, 1, 1):
        counts = counts & ~outside_unborn_unit(person, period, parameters)
    earnings = person("tanf_gross_earned_income", period)
    return spm_unit.sum(where(student | ~counts, 0, earnings))


def nonparent_grandparent(person, period):
    year = period.this_year
    child = person("is_child", year)
    # In larger homes the caretaker could also be another child's parent.
    return (
        person("is_grandparent_raising_grandchild", year)
        & ~person("is_parent", year)
        & ~child
        & (person.household.nb_persons() == 2)
        & (person.household.sum(child) == 1)
    )
