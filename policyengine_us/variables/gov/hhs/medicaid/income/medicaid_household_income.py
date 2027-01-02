from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    listed_parent_adjustment,
    listed_student_household,
    medicaid_claiming_tax_unit_value,
    medicaid_external_claimed_sum,
    medicaid_in_current_tax_household,
)
from policyengine_us.variables.gov.hhs.medicaid.income._non_filer_household import (
    medicaid_filer_spouse_sum,
    medicaid_non_filer_fallback_sum,
    medicaid_non_filer_member_sum,
    medicaid_tax_dependent_spouse_sum,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_household_income_member import (
    annualized_energy_relief,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_has_parent_ids,
)


def annual_income_in_cents(amount, period):
    """Restore whole cents only when they round-trip through source storage."""
    cents = amount.astype(np.float64) * 100
    nearest = np.rint(cents)
    restored = where((nearest / 100).astype(amount.dtype) == amount, nearest, cents)
    return restored * MONTHS_IN_YEAR if period.unit == MONTH else restored


class medicaid_household_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid MAGI household income"
    unit = USD
    documentation = (
        "The sum of the MAGI-based income of every member of the person's "
        "Medicaid household (42 CFR 435.603(d)(1)). Members' amounts are "
        "added before any floor, so a loss of one member, such as a spouse's "
        "business loss on a joint return, offsets the others' income, as it "
        "does in the couple's joint AGI. Only the total is floored at zero, "
        "as Form 8962 combines the taxpayer's and dependents' modified AGIs "
        "'even if one or both of them are negative' before entering a "
        "negative total as zero. In households with parent links "
        "(parent_1_id, parent_2_id), the non-filer household is the members "
        "medicaid_household_size counts, and every member's amount is added "
        "signed. Without links, the non-filer household's parents and "
        "siblings are read from the whole family, except that a filer who "
        "claims a dependent's spouse on another return isn't that dependent's "
        "parent. Those relatives' "
        "amounts are added only when positive (each child's, and each "
        "couple's parents' netted), so a relative outside the household "
        "cannot lower its income. The applicant's own amount and their spouse's "
        "(the other head or spouse of a joint return, a cohabiting spouse "
        "filing separately, or a dependent's spouse whom another return "
        "claims) are added signed and excluded from the relatives' "
        "groups. In a child-age applicant's household, a parent who is also "
        "child-age is counted only as a parent. Unmarried co-resident parents "
        "are each counted only when positive. When both adults report one "
        "child without links, a gap of 18 years or more suggests successive "
        "generations unless either is marked as an unmarried partner. The "
        "child then counts the resident parent even below the filing limit. "
        "Without parent links, two "
        "listed dependents on different returns in a two-person marital unit "
        "share a household if they live together and are not separated. "
        "Each person's dependent_lives_with_spouse answer decides who shares "
        "the household, including false. For an omitted answer, use that "
        "person's marital unit and separation status. The taxable part of a "
        "dependent's Social Security still reads an omitted answer as false "
        "once anyone in the run enters one. "
        "Each counted recipient adds twelve times the taxable Alaska lump "
        "sum only when "
        "ak_energy_relief_received_in_medicaid_assessment_month is true."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.603#d",
        "https://uscode.house.gov/us/usc/t26/s36B/#d-2-A",
        "https://www.irs.gov/pub/irs-prior/i8962--2025.pdf#page=8",
    )

    def formula(person, period, parameters):
        return calculated_medicaid_household_income(person, period, parameters)


def calculated_medicaid_household_income(person, period, parameters):
    """Household dollars before the variable's single-precision storage."""
    non_filer_rules = person("medicaid_uses_non_filer_rules", period)
    # Sum in double-precision cents so offsetting members' cents cancel
    # exactly. Keep fractions of a cent that the source distinguishes.
    member_income = annual_income_in_cents(
        person("medicaid_household_income_member", period), period
    )
    required_to_file = person("medicaid_person_is_required_to_file", period)
    non_filing_dependent = person("medicaid_is_tax_dependent", period) & (
        ~required_to_file
    )
    tax_member_income = where(
        non_filing_dependent,
        0,
        annual_income_in_cents(person("medicaid_magi_person", period), period)
        + annualized_energy_relief(person, period.this_year, parameters) * 100,
    )
    head_or_spouse = person("is_tax_unit_head_or_spouse", period)
    head_spouse_count = person.tax_unit("head_spouse_count", period)
    head_spouse_income = person.tax_unit.sum(head_or_spouse * member_income)
    # As in medicaid_household_size, the other head or spouse is a
    # same-unit spouse only on a joint return (head_spouse_count 2).
    same_unit_spouse_income = where(
        head_or_spouse & (head_spouse_count == 2),
        head_spouse_income - member_income,
        0,
    )
    cohabitating_separate = person.tax_unit("cohabitating_spouses", period) & (
        head_spouse_count == 1
    )
    claimed_by_another_return = person("claimed_as_dependent_on_another_return", period)
    separate_spouse_income = where(
        cohabitating_separate & (head_or_spouse | claimed_by_another_return),
        person.marital_unit.sum(member_income) - member_income,
        0,
    )
    spouse_income = same_unit_spouse_income + separate_spouse_income
    non_filer_household_income = medicaid_non_filer_fallback_sum(
        person, period, member_income, spouse_income, income=True
    )
    # With parent links in the household, sum over the same members that
    # medicaid_household_size counts, adding every selected amount signed.
    has_parent_ids = household_has_parent_ids(person, period)
    non_filer_household_income = where(
        has_parent_ids,
        medicaid_non_filer_member_sum(person, period, member_income),
        non_filer_household_income,
    )
    # A tax household includes the cohabiting spouse of a filer who files
    # separately (42 CFR 435.603(f)(4)), and so do the households of that
    # filer's dependents, which are the filer's (435.603(f)(2)).
    filer_separate_spouse_income = where(
        head_or_spouse | claimed_by_another_return,
        separate_spouse_income,
        person.tax_unit.sum(
            person("is_tax_unit_head", period) * separate_spouse_income
        ),
    )
    tax_member_income_sum = person.tax_unit.sum(
        tax_member_income * medicaid_in_current_tax_household(person, period.this_year)
    )
    tax_household_income = tax_member_income_sum + filer_separate_spouse_income
    # With parent links, every dependent shares the taxpayer's
    # household, including that taxpayer's flagged separately filing
    # spouse. Propagate the head's spouse income once across the unit.
    tax_household_income = where(
        has_parent_ids,
        tax_member_income_sum
        + person.tax_unit.sum(head_or_spouse * separate_spouse_income),
        tax_household_income,
    )
    # With parent links, add the co-resident spouse outside the unit whom
    # medicaid_household_size adds to the unit's tax household.
    tax_household_income = tax_household_income + person.tax_unit.sum(
        medicaid_filer_spouse_sum(person, period, member_income)
    )
    tax_household_income = tax_household_income + medicaid_external_claimed_sum(
        person,
        period,
        person.tax_unit("tax_unit_id", period),
        tax_member_income,
    )
    tax_household_income = tax_household_income + listed_parent_adjustment(
        person, period.this_year, tax_member_income, member_income
    )
    known_claiming_tax_unit = person("medicaid_has_known_claiming_tax_unit", period)
    claimant_tax_household_income = medicaid_claiming_tax_unit_value(
        person, period, tax_household_income
    )

    tax_route_income = where(
        known_claiming_tax_unit,
        claimant_tax_household_income,
        tax_household_income,
    )
    # Add a tax dependent's co-resident spouse, whom
    # medicaid_household_size adds.
    tax_route_income = tax_route_income + medicaid_tax_dependent_spouse_sum(
        person, period, member_income
    )
    household_income = where(
        non_filer_rules, non_filer_household_income, tax_route_income
    )
    household_income = listed_student_household(
        person, period.this_year, tax_member_income, household_income
    )
    # As in medicaid_household_size, a listed adult who files alone.
    household_income = where(
        person("medicaid_listed_adult_files_alone", period),
        member_income,
        household_income,
    )
    # Each member's MAGI-based income can be negative; only the
    # household's total is floored.
    return max_(0, household_income) / 100
