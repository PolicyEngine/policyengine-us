from policyengine_us.model_api import *


# The person-level expenses each itemized deduction is built from. A deduction
# is allocated to the spouse who paid the expense; amounts paid by dependents,
# and any deduction not listed here, cannot be specifically allocated to a
# spouse and are prorated by income.
EXPENSE_SOURCES = {
    "de_capped_real_estate_tax": ["real_estate_taxes"],
    "charitable_deduction": ["total_charitable_donations"],
    "interest_deduction": ["deductible_interest_expense"],
    "casualty_loss_deduction": ["casualty_loss"],
    "wagering_losses_deduction": ["gambling_losses"],
    "itemized_educator_expense_deduction": [
        "itemized_educator_expense_deduction_person"
    ],
}
# Deductions that count only the head's and spouse's expenses, so a
# dependent's expense leaves nothing unallocated.
FILER_ONLY_DEDUCTIONS = (
    "wagering_losses_deduction",
    "itemized_educator_expense_deduction",
)


def _share(numerator, denominator):
    # numerator / denominator, or 0 where the denominator is not positive.
    share = np.zeros_like(denominator)
    mask = denominator > 0
    share[mask] = numerator[mask] / denominator[mask]
    return share


def _split_property_tax(
    person, period, parameters, deductions, property_tax, limit, eligible
):
    """Minimize combined separate tax for one dependent and no care credit."""
    unit = person.tax_unit
    eligible &= (
        unit("de_tax_unit_itemizes", period)
        & (unit("de_dependent_personal_credit_units", period) == 1)
        & (unit("de_cdcc_potential", period) == 0)
    )
    if not eligible.any():
        return deductions

    eitc = unit("de_non_refundable_eitc_potential", period)

    p = parameters(period).gov.states.de.tax.income
    head = person("is_tax_unit_head", period)
    spouse = person("is_tax_unit_spouse", period)
    direction = head.astype(float) - spouse
    personal = p.credits.personal_credits.personal
    aged = person("de_aged_personal_credit_indv", period)
    own = where(
        head,
        ~unit("head_is_dependent_elsewhere", period),
        ~unit("spouse_is_dependent_elsewhere", period),
    )
    fixed = aged + own * personal
    taxable = person("de_agi_indiv", period) - deductions
    head_income = unit.sum(head * taxable)
    spouse_income = unit.sum(spouse * taxable)
    head_paid = unit.sum(head * property_tax)
    spouse_paid = unit.sum(spouse * property_tax)

    # For fixed credits, progressive rates favor equal taxable incomes unless
    # one column can absorb more income tax-free. Invert the schedule to find
    # that column's last fully credited dollar, then respect both column caps.
    thresholds = np.asarray(p.rate.thresholds[1:])
    taxes = p.rate.calc(thresholds)
    midpoint = (head_income + spouse_income) / 2
    original_tax = p.rate.calc(taxable)
    original_best = np.full_like(head_income, np.inf)
    best_tax = np.full_like(head_income, np.inf)
    best_shift = np.zeros_like(head_income)
    # PIT-RES line 27a allows the dependent credit in either column. Trying
    # both EITC recipients gives the same minimum as PIT-RSS line 12 because
    # the larger remaining balance can always use at least as much credit.
    for dependent in (head, spouse):
        for recipient in (head, spouse):
            credits = fixed + dependent * personal + recipient * eitc
            original = unit.sum(max_(original_tax - credits, 0) * (head | spouse))
            original_best = min_(original_best, original)
            covered = np.interp(credits, taxes, thresholds)
            target = midpoint + unit.sum(direction * max_(covered - midpoint, 0))
            shift = min_(
                limit - head_paid, max_(spouse_paid - limit, head_income - target)
            )
            income = taxable - direction * shift
            tax = unit.sum((head | spouse) * max_(p.rate.calc(income) - credits, 0))
            best_shift = where(tax < best_tax, shift, best_shift)
            best_tax = min_(tax, best_tax)
    # Preserve the payer split on ties, including sub-cent rounding noise.
    improves = np.round(best_tax, 2) < np.round(original_best, 2)
    return deductions + where(eligible & improves, direction * best_shift, 0)


class de_itemized_deductions_indv(Variable):
    value_type = float
    entity = Person
    label = "Delaware itemized deductions when married couples are filing separately"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenuefiles.delaware.gov/2022/TY22_PIT-RSA_2022-02_PaperInteractive.pdf",  # § 1109
        "https://delcode.delaware.gov/title30/c011/sc02/index.html",
        # 2023 PIT-RES instructions, line 13: prorate only the deductions that
        # cannot be specifically allocated between spouses.
        "https://revenuefiles.delaware.gov/2023/PIT-RES_TY23_2023-01_Instructions.pdf#page=7",
        # 2023 PIT-RES: combined separate filers share real estate tax
        # subject to the separate limit in each column.
        "https://revenuefiles.delaware.gov/2023/PIT-RES_TY23_2023-01_Instructions.pdf#page=12",
        # 2021 PIT-RES instructions, PDF pages 7, 12: specific allocation
        # where possible; PIT-RSA line 8d includes qualified premiums.
        "https://revenuefiles.delaware.gov/2021/PIT-RES_TY21_2021-01_Instructions.pdf#page=7",
    )
    defined_for = StateCode.DE

    def formula(person, period, parameters):
        p = parameters(period).gov.states.de.tax.income.deductions.itemized
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        # Proration for deductions that cannot be specifically allocated: each
        # spouse's share of the couple's separate income, counting only
        # positive income so that no spouse gets a negative deduction. With no
        # positive income, the spouses split the deduction equally.
        income = head_or_spouse * max_(
            person("adjusted_gross_income_person", period), 0
        )
        total_income = person.tax_unit.sum(income)
        filers = person.tax_unit.sum(head_or_spouse)
        income_share = where(
            total_income > 0,
            _share(income, total_income),
            _share(head_or_spouse * 1.0, filers * 1.0),
        )
        # Allocate each deduction to the spouse who paid the underlying expense.
        allocated = person.empty_array()
        property_tax = None
        for deduction in p.sources:
            expense_sources = EXPENSE_SOURCES.get(deduction)
            if expense_sources is None:
                continue
            amount = person.tax_unit(deduction, period)
            if deduction == "interest_deduction":
                premiums = person.tax_unit(
                    "deductible_mortgage_insurance_premiums", period
                )
                premium_expense = add(
                    person,
                    period,
                    [
                        "mortgage_insurance_premiums",
                        "second_residence_mortgage_insurance_premiums",
                    ],
                )
                total_premium_expense = person.tax_unit.sum(premium_expense)
                filer_premium_expense = person.tax_unit.sum(
                    head_or_spouse * premium_expense
                )
                # Allocate the post-phase-out premium component separately.
                # The federal person allocation conserves the entire amount
                # across filers; retain only the known-payer share here so
                # dependent/unknown expenses use Delaware's income fallback.
                allocated += person(
                    "deductible_mortgage_insurance_premiums_indiv", period
                ) * _share(filer_premium_expense, total_premium_expense)
                amount = max_(amount - premiums, 0)
            expense = add(person, period, expense_sources)
            if deduction in FILER_ONLY_DEDUCTIONS:
                expense = head_or_spouse * expense
            total_expense = person.tax_unit.sum(expense)
            traced = amount * _share(head_or_spouse * expense, total_expense)
            if deduction == "de_capped_real_estate_tax":
                # Prorate only the unknown portion before enforcing both
                # limits. Each spouse must take at least the amount that
                # cannot fit in the other column.
                limit = person.tax_unit("salt_cap", period) / 2
                paid = head_or_spouse * expense
                unknown = max_(amount - person.tax_unit.sum(paid), 0)
                preferred = paid + unknown * income_share
                traced = where(
                    (filers == 2) & head_or_spouse,
                    min_(limit, max_(amount - limit, preferred)),
                    traced,
                )
                # Keep the payer allocation for dependent payments and the
                # income-dependent SALT limits introduced in 2025.
                if period.start.year < 2025:
                    property_tax = traced
                    eligible = (
                        (filers == 2)
                        & (amount < 2 * limit)
                        & (person.tax_unit.sum(paid > limit) == 1)
                        & (total_expense == person.tax_unit.sum(paid))
                    )
            allocated += traced
        allocated *= person.tax_unit("de_itemized_deductions_allowed_share", period)
        # Prorate what could not be specifically allocated.
        unit_deductions = person.tax_unit("de_itemized_deductions_unit", period)
        # An aggregate override can be below the traced deductions; never
        # subtract a negative remainder from either spouse's allocation.
        unallocated = max_(unit_deductions - person.tax_unit.sum(allocated), 0)
        deductions = allocated + unallocated * income_share
        if property_tax is None or not eligible.any():
            return deductions
        return _split_property_tax(
            person, period, parameters, deductions, property_tax, limit, eligible
        )
