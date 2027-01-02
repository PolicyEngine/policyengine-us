from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.taxable_dependent_care_benefits import (
    dependent_line_1e,
)


def entered(population, name, period):
    """Core fills omitted rows of a partially supplied array with zero."""
    sim = population.simulation
    if not has_input_for_period(sim, name, period):
        return np.zeros(population.count, dtype=bool)
    situation = (
        getattr(sim, "situation_input", None)
        or getattr(sim, "_ltss_builder_input", None)
        or {}
    )
    rows = situation.get(population.entity.plural, {})
    mask = []
    for row in rows.values():
        value = row.get(name)
        if isinstance(value, dict):
            value = value.get(str(period), value.get(period.start.year))
        mask.append(value is not None)
    if any(mask) and population.count % len(mask) == 0:
        return np.tile(mask, population.count // len(mask))
    # A direct array input applies to the entire population.
    return np.ones(population.count, dtype=bool)


def cents(amount):
    return np.rint(amount.astype(np.float64) * 100).astype(np.int64)


def california_income(spm_unit, period, parameters):
    # Mirror FCC gross income before storage as float32 can lose a cent.
    person = spm_unit.members
    dependent = person("is_tax_unit_dependent", period)
    dependent_care = dependent_line_1e(person, period, parameters)
    total = np.zeros(person.count, dtype=np.int64)
    for source in parameters(period).gov.irs.gross_income.sources:
        amount = cents(max_(0, add(person, period, [source])))
        if source in DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES:
            own = 0
            for component in DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES[source]:
                own += cents(max_(0, add(person, period, [component])))
            if source == "taxable_social_security":
                own = cents(person("dependent_taxable_social_security", period))
            elif source == "taxable_dependent_care_benefits":
                own = cents(dependent_care)
            elif source == "capital_gains":
                gains = cents(max_(0, person("long_term_capital_gains", period)))
                gains += cents(max_(0, person("short_term_capital_gains", period)))
                own = max_(amount, gains)
            amount = where(dependent, own, amount)
        total += amount
    total -= cents(person("excluded_medicaid_waiver_payments", period))
    gross = entered(person, "irs_gross_income", period)
    if gross.any():
        filer = cents(person("irs_gross_income", period))
        total = where(gross, where(dependent, max_(total, filer), filer), total)
    supplied = entered(person, "fcc_gross_income_person", period)
    if supplied.any():
        total = where(supplied, cents(person("fcc_gross_income_person", period)), total)
    taxable = spm_unit.sum(where(dependent, max_(0, total), total))
    # Entered gross amounts and ratios cover the taxable portion only.
    taxable_ss = where(
        dependent,
        person("dependent_taxable_social_security", period),
        person("taxable_social_security", period),
    )
    untaxed = max_(0, cents(person("social_security", period)) - cents(taxable_ss))
    for source, included in (
        ("alimony_income", "taxable_alimony_income"),
        ("disability_benefits", "taxable_disability_benefits"),
    ):
        untaxed += max_(
            0, cents(person(source, period)) - cents(person(included, period))
        )
    # Wages count before payroll deductions. Care benefits that the sum
    # already holds as taxable income don't count twice.
    taxed_care = person("taxable_dependent_care_benefits", period)
    untaxed += max_(
        0,
        cents(person("employment_income", period))
        - cents(person("irs_employment_income", period))
        - cents(where(dependent, dependent_care, taxed_care)),
    )
    for source in (
        "tax_exempt_pension_income",
        "tax_exempt_interest_income",
        "child_support_received",
        "workers_compensation",
        "ca_state_disability_insurance",
        "pfml_benefits",
        "railroad_benefits",
        "veterans_benefits",
        "survivor_benefits",
        "general_assistance",
        "financial_assistance",
        "gi_cash_assistance",
        "educational_assistance",
        "strike_benefits_excluded_from_gross_income",
        "excluded_medicaid_waiver_payments",
    ):
        untaxed += max_(0, cents(person(source, period)))
    extra = spm_unit.sum(untaxed)
    return taxable + extra, extra


def lifeline_ratio(spm_unit, period):
    ratio = spm_unit("fcc_fpg_ratio", period)
    supplied = entered(spm_unit, "fcc_fpg_ratio", period)
    if period.start.year >= 2025 and supplied.any() and not supplied.all():
        # Round by member before adding, as in fcc_fpg_ratio.
        amounts = spm_unit.members("fcc_gross_income_person", period)
        income = spm_unit.sum(np.round(np.float64(amounts), 2))
        calculated = income / spm_unit("spm_unit_fpg", period)
        ratio = where(supplied, ratio, calculated.astype(np.float32))
    return ratio, supplied


def california_months(spm_unit, period, parameters, ratio, supplied):
    ca = spm_unit.household("state_code_str", period) == "CA"
    months = np.zeros(spm_unit.count, dtype=np.int32)
    if not ca.any() or not parameters(period).gov.states.ca.fcc.lifeline.in_effect:
        return months
    size = spm_unit("spm_unit_size", period)
    income = None
    for month in period.get_subperiods(MONTH):
        limits = parameters(month).gov.states.ca.fcc.lifeline.income_limit
        limit = select(
            [size == 1, size == 2, size == 3, size >= 4],
            [
                limits.one,
                limits.two,
                limits.three,
                limits.four + (size - 4) * limits.additional_person,
            ],
        )
        covered = ca & (limit > 0)
        if not covered.any():
            continue
        if income is None:
            income, untaxed = california_income(spm_unit, period, parameters)
        qualifies = income <= limit * 100
        if supplied.any():
            remaining = limit * 100 - untaxed
            ratio_limit = (remaining / (100 * spm_unit("spm_unit_fpg", period))).astype(
                np.float32
            )
            qualifies = where(supplied, ratio <= ratio_limit, qualifies)
        months += covered & qualifies
    return months


class is_lifeline_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Income-eligible for Lifeline"
    documentation = (
        "Meets federal or state Lifeline income requirements. California alone "
        "adds pre-tax payroll deductions, untaxed Social Security, alimony and "
        "disability benefits, tax-exempt "
        "pensions and interest, child support received, workers' compensation, "
        "state disability insurance, paid leave, railroad, veterans and survivor "
        "benefits, general, financial and guaranteed-income assistance, "
        "educational assistance, strike pay meant as a gift, and "
        "excluded Medicaid waiver payments to calculated or entered taxable income."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/47/54.409",
        "https://statutes.capitol.texas.gov/Docs/UT/htm/UT.55.htm#55.015",
        "https://www.cpuc.ca.gov/consumer-support/financial-assistance-savings-and-discounts/lifeline/california-lifeline-eligibility",
        "https://www.cpuc.ca.gov/-/media/cpuc-website/divisions/communications-division/documents/lifeline/notices-for-carriers/income-limits/notice-to-carriers--ults-household-income-limits-2025-admin-letter-8.pdf",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.fcc.lifeline
        fpg_ratio, supplied = lifeline_ratio(spm_unit, period)

        # Some states expand eligibility beyond federal limit
        state = spm_unit.household("state_code_str", period)
        is_tx = state == "TX"

        # Texas expands to 150% FPG per Texas Utilities Code § 55.015(d-1)
        tx_p = parameters(period).gov.states.tx.uct.lifeline

        # Use state-specific limit where applicable, otherwise federal (135%)
        # Convert to float32 to match fpg_ratio dtype for comparison
        # Without this, float32(1.35) > float64(1.35) due to precision differences
        fpg_limit = where(is_tx, tx_p.fpg_limit, p.fpg_limit).astype(np.float32)

        months = california_months(spm_unit, period, parameters, fpg_ratio, supplied)
        return (fpg_ratio <= fpg_limit) | (months > 0)
