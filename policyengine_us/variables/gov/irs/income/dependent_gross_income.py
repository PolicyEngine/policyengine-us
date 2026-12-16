from policyengine_us.model_api import *

# Gross income sources that dependent_gross_income and dependent_taxable_ss_magi
# replace. The model's taxable unemployment compensation and taxable Social
# Security allocate tax-unit amounts that depend on filing_status, which in
# turn depends on this variable through the qualifying relative test, so
# neither is read here.
DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES = {
    # Start with all compensation for IRC 86(b)(2)(A) modified AGI.
    # Only the gross income test subtracts the IRC 85(c) exclusion below.
    "taxable_unemployment_compensation": ["total_unemployment_compensation"],
    # Only the IRC 86 taxable part of Social Security is gross income. It is
    # computed in dependent_taxable_social_security, on the dependent's own
    # income, and modified AGI is figured without it (IRC 86(b)(2)(A)).
    "taxable_social_security": [],
    # Gross income includes gains but not losses (computed below). Modified
    # AGI nets them, subject to the IRC 1211(b) limit.
    "capital_gains": [],
}


def dependent_income_components(person, period, source):
    if source == "taxable_dependent_care_benefits":
        # Use a reported Form 2441 line 26, including an explicit zero.
        # Computing the claiming unit's exclusion would require its filing
        # status, which depends on this income test. Its care expenses
        # also do not establish an exclusion on the dependent's return.
        simulation = person.simulation
        holder = simulation.get_holder(source)
        if period in holder.get_input_periods(simulation.branch_name):
            return [source]
        # Wages already exclude box 10. Without a reported taxable amount
        # assume no qualifying expenses on the dependent's own return.
        return ["dependent_care_employer_benefits"]
    return DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES.get(source, [source])


class dependent_gross_income(Variable):
    value_type = float
    entity = Person
    label = "Gross income for dependents"
    unit = USD
    documentation = """
    Gross income for dependents, used for the qualifying relative income test
    under IRC 152(d)(1)(B). Mirrors irs_gross_income but calculates income for
    dependents (not head or spouse) instead of non-dependents. Capital gains
    are counted without netting losses, and Social Security counts only to
    the extent it is taxable under IRC 86 on the dependent's own return.
    In 2020, IRC 85(c) excludes qualifying unemployment compensation.
    """
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/61",
        "https://www.law.cornell.edu/uscode/text/26/85#c",
        "https://www.law.cornell.edu/uscode/text/26/86",
        "https://www.law.cornell.edu/uscode/text/26/129#a_2_B",
        "https://www.irs.gov/pub/irs-prior/f2441--2020.pdf#page=2",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2020.pdf#page=88",
        "https://www.law.cornell.edu/uscode/text/26/152#d_1_B",
        # Treas. Reg. 1.61-6(a): gain realized on the sale or exchange of
        # property is included in gross income.
        "https://www.law.cornell.edu/cfr/text/26/1.61-6",
        # IRS Pub. 501 (2022): gross income "includes gains, but not losses",
        # and Social Security counts only when taxable.
        "https://www.irs.gov/pub/irs-prior/p501--2022.pdf#page=2",
        "https://www.irs.gov/pub/irs-prior/p501--2022.pdf#page=19",
    )

    def formula(person, period, parameters):
        sources = parameters(period).gov.irs.gross_income.sources
        gross_income = 0
        for source in sources:
            for component in dependent_income_components(person, period, source):
                # Add positive values only.
                gross_income += max_(0, add(person, period, [component]))

        if "capital_gains" in sources:
            # Long-term and short-term gains are each floored at zero instead
            # of being netted. The floored parts never sum to less than their
            # net, so taking the larger of the two changes nothing when
            # capital_gains is computed from its parts, and keeps a net
            # capital_gains value supplied directly as an input.
            long_term_gains = max_(0, person("long_term_capital_gains", period))
            short_term_gains = max_(0, person("short_term_capital_gains", period))
            net_capital_gains = person("capital_gains", period)
            gross_income += max_(long_term_gains + short_term_gains, net_capital_gains)

        if "taxable_social_security" in sources:
            gross_income += person("dependent_taxable_social_security", period)

        if "taxable_unemployment_compensation" in sources:
            gross_income -= person(
                "dependent_unemployment_compensation_exclusion", period
            )

        # Only dependents' own income is tested.
        is_dependent = ~person("is_tax_unit_head_or_spouse", period)
        return is_dependent * gross_income
