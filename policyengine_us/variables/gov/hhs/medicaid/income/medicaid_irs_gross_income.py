from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    gross_capital_gains,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_tax_exempt_social_security import (
    dependent_magi_taxable_social_security,
)


# The payment, and the part of it that federal law taxes. Gross income counts the
# second; a reform can count the first instead.
ENERGY_RELIEF_SOURCES = ("taxable_ak_energy_relief", "ak_energy_relief")


def magi_dependents(person, period):
    """Apply the filing test only where the entire unit's tax roles agree.

    ACA can infer additional filers, for example in a unit of minors.
    Keep the existing income allocation for every member of those units.
    """
    filer = person("is_aca_filer", period)
    dependent = person("is_tax_unit_dependent", period)
    mismatch = (filer != person("is_tax_unit_head_or_spouse", period)) | (
        filer == dependent
    )
    return dependent & ~person.tax_unit.any(mismatch)


def one_time_energy_relief(person, period, parameters):
    """Alaska's energy relief in gross income, which Medicaid income leaves out.

    42 CFR 435.603(e)(1): "An amount received as a lump sum is counted as
    income only in the month received." Alaska pays the relief once, in
    October, so it doesn't count in the other eleven months. The model has no
    assessment month, and counting the relief all year would deny people who
    qualify in those months. The regular dividend recurs every year and stays
    averaged over twelve months.

    A federal reform can tax the relief under either name, or not at all. That
    doesn't change what the payment is, so Medicaid leaves out what the list of
    gross income sources counts, and nothing when the list counts neither.
    """
    sources = parameters(period).gov.irs.gross_income.sources
    relief = np.zeros(person.count)
    for source in ENERGY_RELIEF_SOURCES:
        if source in sources:
            # As in gross income, count positive amounts only.
            relief = relief + max_(0, person(source, period))
    return relief


class medicaid_irs_gross_income(Variable):
    value_type = float
    entity = Person
    label = "Gross income used for Medicaid MAGI filing-threshold checks"
    documentation = (
        "Gross income for the filing test under 42 CFR 435.603(d)(2). "
        "Where tax roles agree, dependents "
        "exclude qualified Medicaid waiver payments, include "
        "taxable care benefits, count gains before losses and include the "
        "Social Security taxable on their own return. Alaska's energy relief "
        "counts here, because this test asks who must file a federal return; "
        "medicaid_adjusted_gross_income_person leaves it out."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/61",
        "https://www.law.cornell.edu/cfr/text/42/435.603#d_2",
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=2",
        "https://www.irs.gov/pub/irs-drop/n-14-07.pdf#page=5",
    )

    def formula(person, period, parameters):
        dependent = magi_dependents(person, period)
        has_dependents = dependent.any()
        # Add in 64 bits, as irs_gross_income does.
        total = np.zeros(person.count, dtype=np.float64)
        for source in parameters(period).gov.irs.gross_income.sources:
            amount = add(person, period, [source])
            if not has_dependents:
                total += max_(0, amount)
                continue
            if source == "irs_employment_income":
                amount = amount - dependent * person(
                    "excluded_medicaid_waiver_payments", period
                )
            elif source == "capital_gains":
                amount = where(dependent, gross_capital_gains(person, period), amount)
            elif source == "taxable_social_security":
                taxable = dependent_magi_taxable_social_security(
                    person, period, parameters
                )
                amount = where(dependent, taxable, amount)
            total += max_(0, amount)
        return total
