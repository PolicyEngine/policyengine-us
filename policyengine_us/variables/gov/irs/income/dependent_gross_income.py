from policyengine_us.model_api import *

# Gross income sources that dependent_gross_income and dependent_taxable_ss_magi
# replace. The model's taxable unemployment compensation and taxable Social
# Security allocate tax-unit amounts that depend on filing_status, which in
# turn depends on this variable through the qualifying relative test, so
# neither is read here.
DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES = {
    # Start with full compensation for IRC 86(b)(2)(A). Apply IRC 85(c)
    # separately for gross income, after figuring taxable Social Security.
    "taxable_unemployment_compensation": ["total_unemployment_compensation"],
    # Only the IRC 86 taxable part of Social Security is gross income. It is
    # computed in dependent_taxable_social_security, on the dependent's own
    # income, and modified AGI is figured without it (IRC 86(b)(2)(A)).
    "taxable_social_security": [],
    # Gross income includes gains but not losses (computed below). Modified
    # AGI nets them, subject to the IRC 1211(b) limit.
    "capital_gains": [],
    # Dependent care benefits above the IRC 129 exclusion are gross income,
    # but this measure leaves them out. In general, a relative with a child of
    # their own can exclude benefits only if they aren't a dependent (IRC
    # 152(b)(1)), and that depends on the gross income test. The statute
    # doesn't say where to start. There are exceptions: a dependent who is the
    # child's custodial parent (IRC 21(e)(5); Treas. Reg. 1.21-1(b)(5)), or
    # who pays for the care of someone who can't care for themselves (IRC
    # 21(b)(1)(B)), can exclude benefits too, and no input holds which case
    # applies. Measures of a dependent's own return add the taxable
    # benefits with dependent_line_1e. Excluded benefits are already out of
    # irs_employment_income.
    "taxable_dependent_care_benefits": [],
}


def gross_capital_gains(person, period, whole_cents=False):
    """Count gains before losses, preserving a directly supplied net gain."""
    long_term = max_(0, person("long_term_capital_gains", period))
    short_term = max_(0, person("short_term_capital_gains", period))
    net = person("capital_gains", period)
    if whole_cents:
        long_term = np.round(np.float64(long_term), 2)
        short_term = np.round(np.float64(short_term), 2)
        net = np.round(np.float64(net), 2)
    return max_(long_term + short_term, net)


def dependent_positive_income(
    person, period, parameters, excluded_sources=(), *, whole_cents=False
):
    """Positive sources before Social Security, on the same basis as
    dependent_income_and_deductions but before business and capital losses.
    """
    sources = parameters(period).gov.irs.gross_income.sources
    if excluded_sources:
        sources = [source for source in sources if source not in excluded_sources]
    gross_income = 0
    for source in sources:
        components = DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES.get(source, [source])
        for component in components:
            # Add positive values only.
            amount = add(person, period, [component])
            if whole_cents:
                amount = np.round(np.float64(amount), 2)
            gross_income += max_(0, amount)

    if "capital_gains" in sources:
        gross_income += gross_capital_gains(person, period, whole_cents)
    return gross_income


def dependent_uc_exclusion(person, period, parameters):
    """IRC 85(c) on the dependent's return, independent of filer status."""
    irs = parameters(period).gov.irs
    exemption = irs.unemployment_compensation.exemption
    if (
        not getattr(exemption, "amount", 0)
        or "taxable_unemployment_compensation" not in irs.gross_income.sources
    ):
        return person.filled_array(0.0)
    received = max_(0, person("total_unemployment_compensation", period))
    recipient = (
        person("is_tax_unit_dependent", period)
        & ~person("is_tax_unit_head_or_spouse", period)
        & (received > 0)
    )
    if not recipient.any():
        return person.filled_array(0.0)
    cutoff = where(
        person("dependent_lives_with_spouse", period),
        exemption.cutoff["SEPARATE"],
        exemption.cutoff["SINGLE"],
    )
    eligible = recipient & (person("dependent_taxable_uc_agi", period) < cutoff)
    return eligible * min_(received, exemption.amount)


def relative_unemployment_compensation(person, period, parameters, received):
    # The relative test subtracts the exclusion in whole cents. Match that
    # precision only for the excluded part so it cancels exactly. IRC 86
    # and the exclusion's own AGI calculation still use full compensation.
    excluded = dependent_uc_exclusion(person, period, parameters)
    fully_excluded = (excluded > 0) & (
        excluded == person("total_unemployment_compensation", period)
    )
    if not fully_excluded.any():
        return received
    # Only the federal near-limit calculation subtracts the rounded
    # exclusion. When federal income is safely below the limit, New York
    # can still be at the limit and needs the full payment (Tax Law 607).
    limit = parameters(period).gov.irs.income.exemption.amount
    federal = person("dependent_gross_income", period)
    near_federal_limit = np.abs(federal - limit) < 0.05
    return where(
        fully_excluded & near_federal_limit, np.round(np.float64(excluded), 2), received
    )


def dependent_gross_income_amount(person, period, parameters, taxable_social_security):
    """A dependent's gross income with this much taxable Social Security."""
    sources = parameters(period).gov.irs.gross_income.sources
    gross_income = dependent_positive_income(person, period, parameters)
    gross_income -= dependent_uc_exclusion(person, period, parameters)
    gross_income += person("dependent_gross_income_expense_add_back", period)

    if "taxable_social_security" in sources:
        gross_income += taxable_social_security

    # Only dependents' own income is tested.
    is_dependent = ~person("is_tax_unit_head_or_spouse", period)
    return is_dependent * gross_income


class dependent_gross_income(Variable):
    value_type = float
    entity = Person
    label = "Gross income for dependents"
    unit = USD
    documentation = """
    The dependent's gross income for the qualifying relative income test
    under IRC 152(d)(1)(B). Both this test and the Medicaid filing test
    count capital gains before losses and only the Social Security taxable
    under IRC 86 on the dependent's own return. If you enter the total,
    include taxable dependent care benefits even if reported separately.
    """
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/61",
        "https://uscode.house.gov/us/usc/t26/s85/#c",
        "https://www.law.cornell.edu/uscode/text/26/86",
        "https://www.law.cornell.edu/uscode/text/26/152#d_1_B",
        # Treas. Reg. 1.61-6(a): gain realized on the sale or exchange of
        # property is included in gross income.
        "https://www.law.cornell.edu/cfr/text/26/1.61-6",
        # IRS Pub. 501 (2022): gross income "includes gains, but not losses",
        # and Social Security counts only when taxable.
        # PDF pages 2, 19
        "https://www.irs.gov/pub/irs-prior/p501--2022.pdf#page=2",
    )

    def formula(person, period, parameters):
        return dependent_gross_income_amount(
            person,
            period,
            parameters,
            person("dependent_taxable_social_security", period),
        )
