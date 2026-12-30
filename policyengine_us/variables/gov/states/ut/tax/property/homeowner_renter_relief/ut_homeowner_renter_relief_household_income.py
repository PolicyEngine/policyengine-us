from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.irs_gross_income import (
    unrelated_gross_income,
)


class ut_homeowner_renter_relief_household_income(Variable):
    value_type = float
    entity = Household
    label = "Utah homeowner's/renter's relief household income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://tax.utah.gov/relief/homeowner-renter-relief/",
        "https://files.tax.utah.gov/tax/forms/current/tc-90cb.pdf#page=4",
        "https://le.utah.gov/xcode/Title59/Chapter2A/C59-2a_2026010120250507.pdf#page=1",
    )
    documentation = (
        "Counts adult household members' income: federal adjusted gross income "
        "plus nontaxable income (Utah Code 59-2a-101(15), (17)). A tax unit "
        "dependent's adjusted gross income is on their own return "
        "(dependent_adjusted_gross_income). Members under 18 and members who "
        "are a parent or grandparent of the claimant or spouse are left out "
        "(59-2a-101(15)(b)). Reports the selected return's income. Without "
        "an eligible claimant, prefer a return paying rent or property tax, "
        "then an unflagged head, breaking ties in household order."
    )
    defined_for = StateCode.UT

    def formula(household, period, parameters):
        person = household.members
        income = person.tax_unit("ut_homeowner_renter_relief_candidate_income", period)
        # Most homes have a single return or the same total for every return.
        # They need no claimant ranking or prior-year calculations.
        first = household.value_from_first_person(income)
        different = household.max(income) != household.min(income)
        if not np.any(different):
            return first
        head = person("is_tax_unit_head", period)
        flagged = person("is_parent_of_filer_or_spouse", period) | person(
            "is_grandparent_of_filer_or_spouse", period
        )
        priority = (~flagged).astype(int)
        # 2024 supplies prior-year income for the first modeled credit.
        if period.start.year >= 2025:
            selected = person.tax_unit(
                "ut_homeowner_renter_relief_selected_claimant", period
            )
            pays = person.tax_unit.any(
                (person("rent", period) > 0) | (person("real_estate_taxes", period) > 0)
            )
            priority = priority + 2 * pays + 4 * selected
        rank = person.get_rank(person.household, -priority, condition=head)
        ranked = household.sum(income * head * (rank == 0))
        return where(different & household.any(head), ranked, first)


class ut_homeowner_renter_relief_member_income(Variable):
    value_type = float
    entity = Person
    label = "Utah property relief income before excluding relatives"
    unit = USD
    definition_period = YEAR
    reference = "https://files.tax.utah.gov/tax/forms/current/tc-90cb.pdf#page=4"
    defined_for = StateCode.UT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ut.tax.property.homeowner_renter_relief
        person_agi = person("adjusted_gross_income_person", period)
        # Household income counts every member 18 or older (59-2a-101(15)).
        # adjusted_gross_income_person is zero for a tax unit dependent, whose
        # income is on their own return, so a dependent's adjusted gross
        # income comes from that return.
        is_dependent = person("is_tax_unit_dependent", period)
        own_agi = where(
            is_dependent,
            person("dependent_adjusted_gross_income", period),
            person_agi + unrelated_gross_income(person, period, parameters),
        )
        nontaxable_income = person(
            "ut_homeowner_renter_relief_nontaxable_income", period
        )
        is_adult = person("age", period) >= p.adult_age_threshold
        tax_unit_person_agi = person.tax_unit.sum(person_agi)
        tax_unit_agi = person.tax_unit("adjusted_gross_income", period)
        tax_unit_has_adult = (
            person.tax_unit("age_head", period) >= p.adult_age_threshold
        ) | (person.tax_unit("age_spouse", period) >= p.adult_age_threshold)
        # Assign return-only AGI to the head once, before relationship tests.
        tax_unit_agi_fallback = (
            (tax_unit_person_agi == 0)
            * person("is_tax_unit_head", period)
            * tax_unit_has_adult
            * tax_unit_agi
        )
        return (own_agi + nontaxable_income) * is_adult + tax_unit_agi_fallback
