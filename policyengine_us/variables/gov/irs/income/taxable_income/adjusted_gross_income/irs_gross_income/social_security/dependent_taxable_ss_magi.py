from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.dependent_lives_with_spouse import (
    dependent_uses_separate_loss_limit,
)
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES,
    relative_unemployment_compensation,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.taxable_dependent_care_benefits import (
    care_benefits_are_open,
    dependent_line_1e,
)

# Gross income sources whose losses loss_ald deducts from gross income.
BUSINESS_LOSS_SOURCES = [
    "self_employment_income",
    "sstb_self_employment_income",
    "partnership_s_corp_income",
    "farm_operations_income",
    "farm_rent_income",
    "rental_income",
    # Schedule E Part III estate and trust losses (limited_business_loss).
    "estate_income",
]

# Above-the-line deductions the model can attribute to one person, keyed by
# their name in gov.irs.ald.deductions.
PERSON_ABOVE_THE_LINE_DEDUCTIONS = {
    "self_employment_tax_ald": "self_employment_tax_ald_person",
    "self_employed_health_insurance_ald": "self_employed_health_insurance_ald_person",
    "self_employed_pension_contribution_ald": "self_employed_pension_contribution_ald_person",
    "educator_expense_ald": "educator_expense_ald_person",
    "early_withdrawal_penalty": "early_withdrawal_penalty",
    # The dependent's own IRC 219 deduction, figured on their own return; the
    # filer's traditional_ira_deduction is limited to the head and spouse.
    "traditional_ira_deduction": "dependent_traditional_ira_deduction",
    "alimony_expense_ald": "alimony_expense_ald_person",
    # The dependent's own 2020 deduction under former IRC 62(a)(22). IRC
    # 86(b)(2) does not set it aside, so it lowers modified AGI. The filer's
    # charitable_contributions_ald leaves a dependent's gifts out.
    "charitable_contributions_ald": "dependent_charitable_contributions_ald",
}

# Income amounts that the model adds up from other amounts, with their parts.
# amount_in_whole_cents adds the parts again, and has irs_employment_income and
# pre_tax_contributions itself. An amount that isn't here stays as it is.
AMOUNTS_WITH_PARTS = {
    "employment_income": [
        "employment_income_before_lsr",
        "employment_income_behavioral_response",
        "employer_payroll_tax_fixed_employer_cost_change",
    ],
    "self_employment_income": [
        "self_employment_income_before_lsr",
        "self_employment_income_behavioral_response",
    ],
    "sstb_self_employment_income": [
        "sstb_self_employment_income_before_lsr",
        "sstb_self_employment_income_behavioral_response",
    ],
    "partnership_s_corp_income": ["partnership_income", "s_corp_income"],
    "capital_gains": ["short_term_capital_gains", "long_term_capital_gains"],
    "long_term_capital_gains": [
        "long_term_capital_gains_before_response",
        "capital_gains_behavioral_response",
    ],
    "dividend_income": ["ordinary_dividend_income"],
    "ordinary_dividend_income": [
        "qualified_dividend_income",
        "non_qualified_dividend_income",
    ],
    "taxable_pension_income": [
        "taxable_public_pension_income",
        "taxable_private_pension_income",
    ],
    "taxable_retirement_distributions": [
        "taxable_ira_distributions",
        "taxable_401k_distributions",
        "taxable_sep_distributions",
        "taxable_403b_distributions",
        "keogh_distributions",
    ],
    "military_retirement_income": [
        "military_retirement_pay",
        "military_retirement_pay_survivors",
    ],
}


def amount_in_whole_cents(person, period, parameters, name):
    amount = reconstructed_amount(person, period, parameters, name)
    if name == "total_unemployment_compensation":
        return relative_unemployment_compensation(person, period, parameters, amount)
    if name == "rental_income":
        # The relative test adds positive sources. Restore reported expenses
        # once, after flooring losses, as dependent_gross_income does. The
        # own-return calculations use reconstructed_amount for net rent.
        expenses = reconstructed_amount(
            person, period, parameters, "dependent_gross_income_expense_add_back"
        )
        return max_(0, amount) + expenses
    return amount


def reconstructed_amount(person, period, parameters, name):
    """Recover each person's income in 64 bits for the gross income test.

    Prefer whole cents whenever they reproduce the stored float32. Otherwise
    use the shortest decimal that reproduces an entered value. Rebuild sums
    from their parts only within five cents of the calculated amount, so a
    reform that changes the calculation keeps its own amount.
    """
    stored = person(name, period)
    amount = np.round(np.float64(stored), 2)
    if has_input_for_period(person.simulation, name, period):
        fractional = amount.astype(np.float32) != stored
        if fractional.any():
            # NumPy prints float32 values with the fewest digits needed
            # to round-trip. Convert only the entries that need more digits.
            amount[fractional] = stored[fractional].astype(str).astype(np.float64)
        return amount

    def total(names):
        return sum(
            amount_in_whole_cents(person, period, parameters, part) for part in names
        )

    if name == "irs_employment_income":
        wages = total(["employment_income"]) - total(["pre_tax_contributions"])
        parts = max_(0, wages) + total(
            ["md_famli_employer_pickup", "co_famli_employer_pickup"]
        )
    elif name == "pre_tax_contributions":
        parts = total(parameters(period).gov.irs.gross_income.pre_tax_contributions)
    elif name in AMOUNTS_WITH_PARTS:
        parts = total(AMOUNTS_WITH_PARTS[name])
    elif name == "taxable_strike_benefits":
        gift = max_(0, total(["tax_exempt_strike_benefits"]))
        parts = max_(0, total(["strike_benefits"]) - gift)
    elif name == "total_unemployment_compensation":
        reported = total(["unemployment_compensation"])
        modeled = total(["modeled_state_unemployment_compensation"])
        parts = where(reported != 0, reported, modeled)
    else:
        return amount
    return where(np.abs(parts - amount) < 0.05, parts, amount)


def dependent_income_and_deductions(person, period, parameters, whole_cents=False):
    """A dependent's own-return income before above-the-line deductions, and
    the person-level above-the-line deductions to subtract from it.

    Income nets business losses (within the IRC 461(l) limit) and capital
    losses (within the IRC 1211(b) limit) and leaves out Social Security, as
    IRC 86(b)(2) requires. It also leaves out taxable dependent care benefits
    (Form 1040 line 1e), which callers add with dependent_line_1e.

    With whole_cents, each source comes from amount_in_whole_cents and is
    added in 64 bits, for callers that compare the income with a limit.
    """
    p = parameters(period).gov.irs
    sources = p.gross_income.sources
    revoked = p.social_security.taxability.income.revoked_deductions
    ald = [deduction for deduction in p.ald.deductions if deduction not in revoked]
    deduct_losses = "loss_ald" in ald

    # Capital gain distributions net with capital gains and losses on
    # Schedule D (line 13), inside the IRC 1211(b) limit, below.
    net_distributions = (
        "capital_gains" in sources and "non_sch_d_capital_gains" in sources
    )

    # Keep the business loss test separate from the capital loss limit.
    lives_with_spouse = person("dependent_lives_with_spouse", period)

    income = 0
    business_income = 0
    business_loss = 0
    for source in sources:
        components = DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES.get(source, [source])
        for component in components:
            if net_distributions and component == "non_sch_d_capital_gains":
                continue
            amount = add(person, period, [component])
            if whole_cents:
                # IRC 86(b)(2)(A) includes even excluded compensation.
                amount = reconstructed_amount(person, period, parameters, component)
            if deduct_losses and component in BUSINESS_LOSS_SOURCES:
                business_income += max_(0, amount)
                loss = max_(0, -amount)
                if component == "rental_income":
                    # Apply the reported IRC 469 suspension before IRC 461(l).
                    suspended = person("dependent_suspended_rental_loss", period)
                    if whole_cents:
                        suspended = amount_in_whole_cents(
                            person,
                            period,
                            parameters,
                            "dependent_suspended_rental_loss",
                        )
                    loss = max_(0, loss - max_(0, suspended))
                business_loss += loss
            else:
                income += max_(0, amount)

    if deduct_losses:
        # IRC 461(l), as limited_business_loss applies it to the filers:
        # business losses are deductible up to business income plus the
        # threshold, which is infinite while the limit is suspended (2018
        # through 2020).
        threshold = where(
            lives_with_spouse,
            p.ald.loss.max["SEPARATE"],
            p.ald.loss.max["SINGLE"],
        )
        income += business_income - min_(business_loss, business_income + threshold)

    if "capital_gains" in sources:
        # IRC 1211(b): net capital losses are deductible up to the limit,
        # which is lower for a married individual filing separately.
        capital_loss_limit = p.ald.loss.capital.max
        loss_limit = deduct_losses * where(
            dependent_uses_separate_loss_limit(person, period),
            capital_loss_limit["SEPARATE"],
            capital_loss_limit["SINGLE"],
        )
        capital_gains = person("capital_gains", period)
        if net_distributions:
            capital_gains = capital_gains + max_(
                0, person("non_sch_d_capital_gains", period)
            )
        if whole_cents:
            capital_gains = amount_in_whole_cents(
                person, period, parameters, "capital_gains"
            )
            if net_distributions:
                capital_gains = capital_gains + max_(
                    0,
                    amount_in_whole_cents(
                        person, period, parameters, "non_sch_d_capital_gains"
                    ),
                )
        income += max_(capital_gains, -loss_limit)

    if parameters(period).gov.contrib.ubi_center.basic_income.taxable:
        income = income + person("basic_income_person", period)

    deductions = [
        PERSON_ABOVE_THE_LINE_DEDUCTIONS[deduction]
        for deduction in ald
        if deduction in PERSON_ABOVE_THE_LINE_DEDUCTIONS
    ]
    return income, deductions


class dependent_taxable_ss_magi(Variable):
    value_type = float
    entity = Person
    label = "Dependent's modified adjusted gross income for Social Security taxability"
    unit = USD
    documentation = """
    The modified adjusted gross income of IRC 86(b)(2), figured on a
    dependent's own return: adjusted gross income without taxable Social
    Security, without the exclusions and deductions of IRC 85(c), 135, 137,
    221, 911, 931 and 933, plus tax-exempt interest. Unlike the qualifying
    relative gross income test, losses and above-the-line deductions reduce
    it. Above-the-line deductions the model records only for the tax unit
    (health savings account contributions) are not attributed to
    dependents. The IRC 461(l) excess business loss limit applies to the
    dependent's own business income and losses.
    """
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/86#b_2",
        "https://www.law.cornell.edu/uscode/text/26/62#a",
        "https://www.law.cornell.edu/uscode/text/26/1211#b",
        # IRS Pub. 915 (2022), Worksheet 1, lines 3 through 8.
        "https://www.irs.gov/pub/irs-prior/p915--2022.pdf#page=16",
    )

    def formula(person, period, parameters):
        income, deductions = dependent_income_and_deductions(person, period, parameters)

        def modified_agi(income):
            adjusted_gross_income = income - add(person, period, deductions)
            # IRC 86(b)(2)(B): tax-exempt interest is added back.
            return adjusted_gross_income + person("tax_exempt_interest_income", period)

        # IRC 129(a)(2)(B) puts taxable dependent care benefits in gross
        # income, and IRC 86(b)(2)(A) does not set them aside.
        return where(
            care_benefits_are_open(person, period, parameters),
            modified_agi(income),
            modified_agi(income + dependent_line_1e(person, period, parameters)),
        )
