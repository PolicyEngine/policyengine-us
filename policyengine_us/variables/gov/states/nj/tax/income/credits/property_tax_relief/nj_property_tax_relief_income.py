from policyengine_us.model_api import *


class nj_property_tax_relief_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey property tax relief application income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.nj.gov/treasury/taxation/relief.shtml#collapsePAS",
        # 2025 PAS-1 instructions, lines a-f: combined income of the
        # applicant and spouse; line a is NJ-1040 line 27, and line d is a
        # disability pension that "is not reported on Form NJ-1040"
        "https://www.nj.gov/treasury/taxation/pdf/25-pas1in.pdf#page=9",
        # N.J.S.A. 54:4-8.75b, "Income" (P.L. 2024, c. 88, s. 1)
        "https://pub.njleg.state.nj.us/Bills/2024/PL24/88_.PDF#page=2",
        # 2025 NJ-1040 instructions, line 20a: disability pensions are not
        # taxed until the year the recipient turns 65
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2025/1040i.pdf#page=15",
    )
    defined_for = StateCode.NJ

    def formula_2024(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.nj.tax.income.credits.property_tax_relief.income

        # Income is the applicant's and spouse's. A dependent's income is on
        # the dependent's own return.
        nj_gross_income = tax_unit_non_dep_add(tax_unit, period, ["nj_gross_income"])
        additional_sources = tax_unit_non_dep_add(
            tax_unit, period, p.additional_sources
        )

        person = tax_unit.members
        is_dependent = person("is_tax_unit_dependent", period)
        age = person("age", period)
        full_retirement_age = (
            person("ss_full_retirement_age_months", period) / MONTHS_IN_YEAR
        )
        # PAS-1 line d: a total and permanent disability pension received
        # before it converts to a regular pension. Covers permanent-disability
        # wage substitutes, not VA or military benefits.
        total_disability_payments = person("total_disability_payments", period)
        disability_pension = (
            ~is_dependent * (age < full_retirement_age) * total_disability_payments
        )
        # The pension is not on NJ-1040 line 27, which line a reports.
        # total_disability_payments is also counted in employment_income or in
        # taxable_disability_benefits, and nj_gross_income holds the part in
        # employment_income (through nj_wages), so line a leaves that part out
        # and line d counts the pension once.
        pension_outside_disability_benefits = max_(
            disability_pension - person("taxable_disability_benefits", period), 0
        )
        pension_in_wages = min_(
            pension_outside_disability_benefits, person("nj_wages", period)
        )

        return (
            nj_gross_income
            - tax_unit.sum(pension_in_wages)
            + additional_sources
            + tax_unit.sum(disability_pension)
        )
