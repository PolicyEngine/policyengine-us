from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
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
        "are each counted only when positive. Without parent links, two "
        "listed dependents on different returns in a two-person marital unit "
        "share a household if they live together and are not separated. "
        "Entering dependent_lives_with_spouse anywhere defaults missing "
        "entries to false for the whole run (policyengine-core #810). "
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


def _source_income_in_cents(person, period, parameters, magi, entered):
    """Recover wages and interest only for households with known components."""
    rules = parameters(period).gov
    gross = rules.irs.gross_income
    sources = gross.sources
    if (
        "irs_employment_income" not in sources
        or "taxable_interest_income" not in sources
    ):
        return magi
    # An entered intermediate replaces the calculation leading up to it.
    known = person.filled_array(True)
    for name in (
        "medicaid_magi_person",
        "medicaid_adjusted_gross_income_person",
        "medicaid_irs_gross_income",
        "irs_employment_income",
    ):
        supplied = entered(person, name, period)
        if supplied is not None:
            known &= ~supplied
    if not known.any():
        return magi

    def cents(name):
        amount = person(name, period)
        # A neighbouring cent can have the very same stored representation.
        nearest = np.rint(amount.astype(np.float64) * 100)
        for offset in (-1, 1):
            neighbour = ((nearest + offset) / 100).astype(amount.dtype)
            known[:] &= neighbour != amount
        return annual_income_in_cents(amount, period)

    # Use the permitted contributions (after caps), before their sum is stored.
    deductions = np.zeros(person.count, dtype=np.float64)
    for name in gross.pre_tax_contributions:
        deductions += cents(name)
    supplied = entered(person, "pre_tax_contributions", period)
    if supplied is not None:
        deductions = where(supplied, cents("pre_tax_contributions"), deductions)
    wages = max_(0, cents("employment_income") - deductions)
    wages += cents("md_famli_employer_pickup")
    rebuilt = max_(0, wages) + max_(0, cents("taxable_interest_income"))

    # A match at MAGI storage precision alone cannot rule out a small
    # deduction, addition or another gross income source.
    for source in sources:
        if source not in ("irs_employment_income", "taxable_interest_income"):
            known &= add(person, period, [source]) == 0
    known &= person("excluded_medicaid_waiver_payments", period) == 0
    known &= person("above_the_line_deductions_person", period) == 0
    if rules.contrib.ubi_center.basic_income.taxable:
        known &= person("basic_income_person", period) == 0
    for name in rules.hhs.medicaid.income.modification:
        if name == "tax_exempt_interest_income":
            known &= person(name, period) == 0
        elif name in ("section_911_excluded_income", "tax_exempt_social_security"):
            known &= person.tax_unit(name, period) == 0
        else:
            return magi
    known &= person("social_security", period) == 0
    known &= person("medicaid_irs_gross_income", period) == person(
        "medicaid_magi_person", period
    )
    return where(person.household.any(~known), magi, rebuilt)


def calculated_medicaid_household_income(person, period, parameters, entered=None):
    """Household dollars before the variable's single-precision storage."""
    non_filer_rules = person("medicaid_uses_non_filer_rules", period)
    # Sum in double-precision cents so offsetting members' cents cancel
    # exactly. Keep fractions of a cent that the source distinguishes.
    member_income = annual_income_in_cents(
        person("medicaid_household_income_member", period), period
    )
    magi = annual_income_in_cents(person("medicaid_magi_person", period), period)
    if parameters is not None:
        # Only the eligibility comparison requests the source calculation.
        # Keep exclusions and explicitly supplied member amounts intact.
        rebuilt = _source_income_in_cents(person, period, parameters, magi, entered)
        included = (member_income != 0) & (member_income == magi)
        supplied = entered(person, "medicaid_household_income_member", period)
        if supplied is not None:
            included &= ~supplied
        member_income = where(included, rebuilt, member_income)
        magi = rebuilt
    required_to_file = person("medicaid_person_is_required_to_file", period)
    non_filing_dependent = person("medicaid_is_tax_dependent", period) & (
        ~required_to_file
    )
    tax_member_income = where(
        non_filing_dependent,
        0,
        magi + annualized_energy_relief(person, period.this_year, parameters) * 100,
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
    # Each member's MAGI-based income can be negative; only the
    # household's total is floored.
    return max_(0, household_income) / 100
