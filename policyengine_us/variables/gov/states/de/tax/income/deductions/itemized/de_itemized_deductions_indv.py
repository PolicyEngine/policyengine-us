from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.salt import (
    payments_count_on_return,
)
from policyengine_us.variables.household.expense.tax.casualty_loss_from_declared_disaster import (
    loss_from_declared_disaster,
)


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


def _filer_casualty_loss(person, period, parameters, filer):
    """Use stated disaster losses unless the deduction needs other possible losses."""
    loss = filer * person("casualty_loss", period)
    if parameters(period).gov.irs.deductions.itemized.casualty.active:
        return loss
    unit = person.tax_unit
    possible, stated = [
        filer * loss_from_declared_disaster(person, period, count_if_not_stated)
        for count_if_not_stated in (True, False)
    ]

    def cents(amount):
        return np.rint(100 * amount.astype(np.float64))

    # A deduction above the stated losses needs a loss with an unstated
    # cause too, but only if the possible losses can explain the amount.
    deduction = cents(unit("casualty_loss_deduction", period))
    stated_total = unit.sum(stated)
    possible_total = unit.sum(possible)
    needs_others = (deduction > cents(stated_total)) & (
        deduction <= cents(possible_total)
    )
    loss = where(possible_total > 0, possible, loss)
    return where((stated_total > 0) & ~needs_others, stated, loss)


def _split_property_tax(
    person, period, parameters, deductions, property_tax, limit, eligible
):
    """Minimize combined separate tax across property tax and credit splits."""
    unit = person.tax_unit
    # The care credit can switch columns when taxable incomes cross.
    eligible &= unit("de_tax_unit_itemizes", period) & (
        unit("de_cdcc_potential", period) == 0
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
    # Both columns must stay between zero and the cap. Section 68 reduces
    # the deduction that moves by the same fraction as the original amounts.
    share = unit("de_itemized_deductions_allowed_share", period)
    lower = max_(-head_paid, spouse_paid - limit) * share
    upper = min_(spouse_paid, limit - head_paid) * share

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
    # PIT-RES line 27a lets filers divide whole dependent credits. Trying
    # both EITC recipients gives the same minimum as PIT-RSS line 12 because
    # the larger remaining balance can always use at least as much credit.
    units = unit("de_dependent_personal_credit_units", period)
    for n in range(int(units[eligible].max()) + 1):
        head_units = min_(n, units)
        dependent = head * head_units + spouse * (units - head_units)
        for recipient in (head, spouse):
            credits = fixed + dependent * personal + recipient * eitc
            original = unit.sum(max_(original_tax - credits, 0) * (head | spouse))
            original_best = min_(original_best, original)
            covered = np.interp(credits, taxes, thresholds)
            target = midpoint + unit.sum(direction * max_(covered - midpoint, 0))
            shift = min_(upper, max_(lower, head_income - target))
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
    documentation = (
        "For eligible combined separate filers, the model chooses the lowest-tax "
        "property tax split allowed by both column limits. Couples who chose a "
        "different split can enter de_itemized_deductions_indv for both spouses."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenuefiles.delaware.gov/2019/tim_2019_01.pdf",
        "https://revenuefiles.delaware.gov/2024/PIT_2024_Forms/PIT_Instructions/PIT-RES_TY24_2024-01_Instructions.pdf#page=12",
        "https://revenuefiles.delaware.gov/2025/PITForms_Instructions/Instructions/PIT-RES_Instructions_2025-01.pdf#page=12",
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
            if deduction in ("de_capped_real_estate_tax", "charitable_deduction"):
                expense = (
                    payments_count_on_return(person.tax_unit.reference_entity, period)
                    * expense
                )
            elif deduction == "casualty_loss_deduction":
                expense = _filer_casualty_loss(
                    person, period, parameters, head_or_spouse
                )
            elif deduction in FILER_ONLY_DEDUCTIONS:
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
                # TIM 2019-1 applies from 2018. Skip a full cap, where only one split fits.
                if period.start.year >= 2018:
                    property_tax = traced
                    unit = person.tax_unit
                    eligible = (
                        (filers == 2)
                        & (amount > 0)
                        & (amount < 2 * limit)
                        & (total_expense == unit.sum(paid))
                    )
                    # Preserve the existing election for inferred pairs.
                    legacy = (
                        (period.start.year < 2025)
                        & (unit("de_dependent_personal_credit_units", period) == 1)
                        & (unit.sum(paid > limit) == 1)
                    )
                    marital = person.marital_unit.reference_entity.members_entity_id
                    shared = unit.max(where(head_or_spouse, marital, -1)) == unit.min(
                        where(head_or_spouse, marital, np.inf)
                    )
                    married = shared | unit("tax_unit_roles_supplied", period)
                    if has_input_for_period(
                        person.simulation, "is_tax_unit_spouse", period
                    ):
                        married |= unit.any(person("is_tax_unit_spouse", period))
                    if has_input_for_period(person.simulation, "filing_status", period):
                        status = unit("filing_status", period)
                        values = status.possible_values
                        married |= (status == values.JOINT) | (
                            status == values.SEPARATE
                        )
                    eligible &= legacy | married
                    # While the SALT phase-out applies, require an unreduced
                    # cap under both joint and separate income tests.
                    salt = parameters(
                        period
                    ).gov.irs.deductions.itemized.salt_and_real_estate
                    if salt.phase_out.in_effect:
                        threshold = salt.phase_out.threshold
                        magi = unit("agi_plus_section_911_931_933_exclusions", period)
                        eligible &= (magi <= threshold.JOINT) & (
                            unit.max(income) <= threshold.SEPARATE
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
