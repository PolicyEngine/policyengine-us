from policyengine_us.model_api import *


class id_iccp_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Idaho Child Care Program countable income"
    defined_for = StateCode.ID
    reference = (
        # PDF pages 7-9, 11-12
        "https://adminrules.idaho.gov/rules/current/16/160612.pdf#page=7",
        "https://adminrules.idaho.gov/rules/current/16/160602.pdf#page=6",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.dhw.iccp
        person = spm_unit.members
        age = person("age", period.this_year)
        # IDAPA 16.06.12.072.01 excludes a dependent child's earnings unless
        # the child is a parent seeking or receiving child care benefits. We
        # don't track the "seeking or receiving benefits" condition at the
        # moment, so we count earnings for any parent under 18.
        is_parent = person("is_parent", period.this_year)
        child_earnings_counted = (
            age >= p.income.child_earnings_age_threshold
        ) | is_parent
        # IDAPA 16.06.12.075.03.b.i disallows self-employment net losses, so we
        # floor self-employment income at zero per person before it can offset
        # other earnings.
        self_employment_per_person = add(
            person, period, p.income.self_employment_sources
        )
        self_employment_floored = max_(self_employment_per_person, 0)
        earned_per_person = (
            add(person, period, p.income.earned_sources)
            - self_employment_per_person
            + self_employment_floored
        )
        # IDAPA 16.06.12.072.13 excludes licensed foster parents' income
        # when determining eligibility for a foster child. Use care hours to
        # identify applicants, falling back to all eligible children when no
        # eligible child has reported hours.
        eligible_child = person("id_iccp_eligible_child", period)
        in_care = person("childcare_hours_per_week", period.this_year) > 0
        eligible_in_care = eligible_child & in_care
        applicant_child = where(
            spm_unit.project(spm_unit.any(eligible_in_care)),
            eligible_in_care,
            eligible_child,
        )
        in_foster_care = person("is_in_foster_care", period)
        foster_only = spm_unit.any(applicant_child) & spm_unit.all(
            ~applicant_child | in_foster_care
        )
        # Tax heads and spouses proxy for foster parents. Children can head
        # their own tax units, so keep income for foster and eligible children,
        # and for anyone under 18, since IDAPA 16.06.02.201.01 licenses adults.
        possible_foster_parent = (
            person("is_tax_unit_head_or_spouse", period.this_year)
            & ~person("is_child", period.this_year)
            & ~in_foster_care
            & ~eligible_child
        )
        # IDAPA 16.06.12.104.03 puts a parent's dependents in the family, so
        # keep the income of a dependent who files a separate return. If that
        # leaves no one, the dependents are the only possible license holders.
        independent = possible_foster_parent & ~person(
            "claimable_as_dependent_on_another_return", period.this_year
        )
        foster_parent = where(
            spm_unit.project(spm_unit.any(independent)),
            independent,
            possible_foster_parent,
        )
        count_income = ~(spm_unit.project(foster_only) & foster_parent)
        count_earnings = child_earnings_counted & count_income
        earned_income = spm_unit.sum(where(count_earnings, earned_per_person, 0))
        # IDAPA 16.06.12.075.03.a deducts a standard 50% of gross
        # self-employment income as an expense allowance. We don't track
        # per-person self-employment expenses at the moment, so the
        # actual-expense alternative in 075.03.b is not modeled.
        gross_self_employment_income = spm_unit.sum(
            where(count_earnings, self_employment_floored, 0)
        )
        self_employment_deduction = (
            gross_self_employment_income * p.income.self_employment_deduction_rate
        )
        # Aggregate each source across the unit before adding sources to
        # preserve precision at the income limit.
        unearned_by_source = [
            spm_unit.sum(where(count_income, person(source, period), 0))
            for source in p.income.unearned_sources
        ]
        unearned_income = sum(unearned_by_source)
        deductions = add(spm_unit, period, p.income.deductions)
        # IDAPA 16.06.12.073 child support deduction: we don't track the
        # legal-obligation-vs-actual-paid distinction (lesser of obligation or
        # actual) nor the gating to child support recipients at the moment.
        return max_(
            earned_income - self_employment_deduction + unearned_income - deductions,
            0,
        )
