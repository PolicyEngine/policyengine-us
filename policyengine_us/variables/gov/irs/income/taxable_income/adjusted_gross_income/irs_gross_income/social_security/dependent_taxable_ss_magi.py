from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.dependent_lives_with_spouse import (
    has_marital_partner,
)
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES,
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

# Rental and farm rental are passive in the model. The other Schedule E
# totals have separately reported passive components.
PASSIVE_BUSINESS_SOURCES = {
    "rental_income": "rental_income",
    "farm_rent_income": "farm_rent_income",
    "partnership_s_corp_income": "passive_partnership_s_corp_income",
    "estate_income": "passive_estate_income",
}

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
}


def dependent_business_loss(person, period, p, sources):
    business_income = 0
    business_loss = 0
    passive_income = 0
    passive_loss = 0
    for source in sources:
        if source not in BUSINESS_LOSS_SOURCES:
            continue
        amount = person(source, period)
        income = max_(0, amount)
        loss = max_(0, -amount)
        business_income += income
        business_loss += loss
        if source in PASSIVE_BUSINESS_SOURCES:
            passive = person(PASSIVE_BUSINESS_SOURCES[source], period)
            # Only classify the income and losses present in each net source.
            passive_income += min_(income, max_(0, passive))
            passive_loss += min_(loss, max_(0, -passive))

    # Form 461 applies after the passive activity loss limitation.
    allowance = max_(0, person("dependent_passive_loss_allowance", period))
    business_loss -= max_(0, passive_loss - passive_income - allowance)

    # IRC 461(l) applies on the dependent's own return.
    threshold = where(
        person("dependent_lives_with_spouse", period),
        p.ald.loss.max["SEPARATE"],
        p.ald.loss.max["SINGLE"],
    )
    return min_(business_loss, business_income + threshold)


def dependent_net_capital_gains(person, period, p, sources, deduct_losses):
    # Schedule D line 13 nets capital gain distributions with other gains
    # and losses before applying the IRC 1211(b) limit.
    capital_gains = person("capital_gains", period)
    if "non_sch_d_capital_gains" in sources:
        capital_gains = capital_gains + max_(
            0, person("non_sch_d_capital_gains", period)
        )
    limit = p.ald.loss.capital.max
    married = has_marital_partner(person, period) | person(
        "dependent_lives_with_spouse", period
    )
    loss_limit = deduct_losses * where(married, limit["SEPARATE"], limit["SINGLE"])
    return max_(capital_gains, -loss_limit)


def dependent_income_and_deductions(person, period, parameters):
    """A dependent's own-return income before above-the-line deductions, and
    the person-level above-the-line deductions to subtract from it.

    Income nets allowable business and capital losses and leaves out
    Social Security, as IRC 86(b)(2) requires.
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

    income = 0
    for source in sources:
        components = DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES.get(source, [source])
        for component in components:
            if net_distributions and component == "non_sch_d_capital_gains":
                continue
            income += max_(0, add(person, period, [component]))

    if deduct_losses:
        income -= dependent_business_loss(person, period, p, sources)

    if "capital_gains" in sources:
        income += dependent_net_capital_gains(person, period, p, sources, deduct_losses)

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
    dependent's own business income and losses after passive loss limits.
    """
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/86#b_2",
        "https://www.law.cornell.edu/uscode/text/26/62#a",
        "https://www.law.cornell.edu/uscode/text/26/1211#b",
        "https://www.irs.gov/pub/irs-prior/i461--2025.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/i1040sd--2025.pdf#page=3",
        # IRS Pub. 915 (2022), Worksheet 1, lines 3 through 8.
        "https://www.irs.gov/pub/irs-prior/p915--2022.pdf#page=16",
    )

    def formula(person, period, parameters):
        income, deductions = dependent_income_and_deductions(person, period, parameters)
        adjusted_gross_income = income - add(person, period, deductions)
        # IRC 86(b)(2)(B): tax-exempt interest is added back.
        return adjusted_gross_income + person("tax_exempt_interest_income", period)
