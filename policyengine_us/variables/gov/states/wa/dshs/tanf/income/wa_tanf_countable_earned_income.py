from policyengine_us.model_api import *


class wa_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington TANF countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-450-0170&pdf=true#page=1",
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-404-0005&pdf=true#page=1",
    )
    defined_for = StateCode.WA

    def formula(spm_unit, period, parameters):
        gross_earned = add(spm_unit, period, ["tanf_gross_earned_income"])
        p = parameters(period)
        deductions = p.gov.states.wa.dshs.tanf.income.deductions
        disregard = deductions.earned_income_disregard

        if disregard.in_effect:
            remainder = max_(gross_earned - disregard.amount, 0)
        else:
            remainder = gross_earned

        countable_earned = remainder * (1 - disregard.rate)
        care = deductions.dependent_care
        if not care.in_effect:
            return countable_earned

        person = spm_unit.members
        year = period.this_year
        age = person("age", year)
        tanf_age_limit = p.gov.hhs.tanf.cash.eligibility.age_limit
        child_age_limit = where(
            person("is_in_secondary_school", year),
            tanf_age_limit.student,
            tanf_age_limit.non_student,
        )
        is_dependent_child = (age < child_age_limit) | person(
            "wa_sfa_student_pathway_eligible", period
        )
        is_incapacitated_adult = person("is_adult", year) & person(
            "is_incapable_of_self_care", year
        )
        adult_expenses = max_(person("care_expenses", period), 0)
        # Apply one cap when an adult student has adult care expenses.
        is_dependent_child &= ~(is_incapacitated_adult & (adult_expenses > 0))

        monthly_hours = spm_unit.max(person("monthly_hours_worked", year))
        standard_cap = care.standard_cap.calc(monthly_hours)
        young_child_cap = care.young_child_cap.calc(monthly_hours)
        young_children = spm_unit.sum(
            is_dependent_child & (age < care.young_child_age_limit)
        )
        older_children = spm_unit.sum(is_dependent_child) - young_children
        child_cap = young_children * young_child_cap + older_children * standard_cap

        # Net child care is reported for the unit. Adult care is reported per person.
        child_expenses = max_(spm_unit("childcare_expenses", period), 0)
        child_deduction = min_(child_expenses, child_cap)
        adult_deduction = spm_unit.sum(
            where(
                is_incapacitated_adult,
                min_(adult_expenses, spm_unit.project(standard_cap)),
                0,
            )
        )

        # Deduct care paid before approval. RCA uses applicant treatment
        # because the model has no RCA enrollment input.
        enrolled = spm_unit("is_tanf_enrolled", period)
        care_deduction = where(enrolled, 0, child_deduction + adult_deduction)
        return max_(countable_earned - care_deduction, 0)
