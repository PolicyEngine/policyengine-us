from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.taxable_dependent_care_benefits import (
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


def dependent_income_and_deductions(person, period, parameters, whole_cents=False):
    """A dependent's own-return income before above-the-line deductions, and
    the person-level above-the-line deductions to subtract from it.

    Income nets business losses (within the IRC 461(l) limit) and capital
    losses (within the IRC 1211(b) limit) and leaves out Social Security, as
    IRC 86(b)(2) requires. It also leaves out taxable dependent care benefits
    (Form 1040 line 1e), which callers add with dependent_line_1e.

    With whole_cents, each source is rounded to the cent and added in 64
    bits, for callers that compare the income with a limit.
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

    # A dependent who lives with their spouse files separately; any other
    # files as single.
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
                amount = np.round(np.float64(amount), 2)
            if deduct_losses and component in BUSINESS_LOSS_SOURCES:
                business_income += max_(0, amount)
                business_loss += max_(0, -amount)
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
            lives_with_spouse,
            capital_loss_limit["SEPARATE"],
            capital_loss_limit["SINGLE"],
        )
        capital_gains = person("capital_gains", period)
        if net_distributions:
            capital_gains = capital_gains + max_(
                0, person("non_sch_d_capital_gains", period)
            )
        if whole_cents:
            capital_gains = np.round(np.float64(capital_gains), 2)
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
        # IRC 129(a)(2)(B) puts taxable dependent care benefits in gross
        # income, and IRC 86(b)(2)(A) does not set them aside.
        income = income + dependent_line_1e(person, period, parameters)
        adjusted_gross_income = income - add(person, period, deductions)
        # IRC 86(b)(2)(B): tax-exempt interest is added back.
        return adjusted_gross_income + person("tax_exempt_interest_income", period)
