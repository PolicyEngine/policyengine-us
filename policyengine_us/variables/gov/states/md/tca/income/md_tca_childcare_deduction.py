from policyengine_us.model_api import *


class md_tca_childcare_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maryland TCA childcare deduction"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = "https://www.law.cornell.edu/regulations/maryland/COMAR-07-03-03-13"

    def formula(spm_unit, period, parameters):
        child = spm_unit.members("is_child", period.this_year)
        return capped_care_expenses(spm_unit, period, parameters, child)

    # The two dates of md_tca_assistance_unit_size: a child on SSI is outside
    # the unit, and so is an undocumented child from December 2022.
    def formula_2022_11(spm_unit, period, parameters):
        person = spm_unit.members
        on_ssi = person("ssi", period) > 0
        child = person("is_child", period.this_year) & ~on_ssi
        return capped_care_expenses(spm_unit, period, parameters, child)

    def formula_2022_12_01(spm_unit, period, parameters):
        person = spm_unit.members
        on_ssi = person("ssi", period) > 0
        immigration_status = person("immigration_status", period.this_year)
        undocumented = (
            immigration_status == immigration_status.possible_values.UNDOCUMENTED
        )
        child = person("is_child", period.this_year) & ~(on_ssi | undocumented)
        return capped_care_expenses(spm_unit, period, parameters, child)


def capped_care_expenses(spm_unit, period, parameters, child_in_unit):
    # Per COMAR 07.03.03.13.E(3)(c), the deduction covers payments for
    # the care of each child in the assistance unit or an incapacitated
    # adult living in the home, capped at actual expenses, "not to
    # exceed" per person based on employment hours: $200 for 100+
    # hours/month, $100 for <100 hours.
    person = spm_unit.members
    # Another person's entry of is_adult would make it false here, so go by age.
    adult_age = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit.non_student
    incapacitated_adult = (person("age", period.this_year) >= adult_age) & person(
        "is_incapable_of_self_care", period.this_year
    )
    num_care_recipients = spm_unit.sum(child_in_unit | incapacitated_adult)
    monthly_hours = person("monthly_hours_worked", period.this_year)
    # The hours of a grown child outside the unit can't raise the cap. An
    # incapacitated adult can receive care at home even outside the unit, and
    # the payments are entered on that person, so they count.
    include = ~person("md_tca_excluded_adult_child", period)
    max_monthly_hours = spm_unit.max(where(include, monthly_hours, 0))
    p = parameters(period).gov.states.md.tca.income.deductions
    # Maximum deduction per care recipient based on monthly work hours
    per_person_cap = p.childcare_expenses.cap.calc(max_monthly_hours)
    max_deduction = per_person_cap * num_care_recipients
    # Actual care expenses (capped at regulatory maximum).
    childcare_expenses = spm_unit("childcare_expenses", period)
    adult_care_expenses = spm_unit.sum(
        where(include | incapacitated_adult, person("care_expenses", period), 0)
    )
    return min_(childcare_expenses + adult_care_expenses, max_deduction)
