from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    gross_capital_gains,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_tax_exempt_social_security import (
    dependent_magi_adjustments,
)


def with_magi_roles(person, period):
    """Return the members with the MAGI filers as the only head and spouse.

    is_aca_filer completes an absent or partial head and spouse, as when every
    member is a minor. The tax variables still treat an inferred filer as a
    dependent, and a leftover non-dependent as a filer. Where the two differ,
    calculate the return in a branch that gives every member one role. The
    branch keeps every supplied input.
    """
    filer = person("is_aca_filer", period)
    if np.array_equal(~filer, person("is_tax_unit_dependent", period)):
        return person
    # Keep a known head or spouse. Otherwise the older filer is the head.
    order = (
        person("is_tax_unit_spouse", period) * 1_000
        - person("is_tax_unit_head", period) * 1_000
        - person("age", period)
    )
    head = person.get_rank(person.tax_unit, order, filer) == 0
    return get_override_branch(
        person.simulation,
        "medicaid_magi_roles",
        period,
        {
            "is_aca_filer": filer,
            "is_tax_unit_dependent": ~filer,
            "is_tax_unit_head": head,
            "is_tax_unit_spouse": filer & ~head,
        },
    ).populations["person"]


class medicaid_irs_gross_income(Variable):
    value_type = float
    entity = Person
    label = "Gross income used for Medicaid MAGI filing-threshold checks"
    documentation = (
        "Gross income for the filing test under 42 CFR 435.603(d)(2). "
        "Filers, including inferred filers, keep their gross income sources. "
        "Other members exclude qualified Medicaid waiver payments, include "
        "taxable care benefits, count gains before losses and include the "
        "Social Security taxable on their own return."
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
        person = with_magi_roles(person, period)
        dependent = ~person("is_aca_filer", period)
        total = 0
        for source in parameters(period).gov.irs.gross_income.sources:
            amount = add(person, period, [source])
            if source == "irs_employment_income":
                amount = amount - dependent * person(
                    "excluded_medicaid_waiver_payments", period
                )
            elif source == "capital_gains":
                amount = where(dependent, gross_capital_gains(person, period), amount)
            elif source == "taxable_social_security":
                _, taxable = dependent_magi_adjustments(person, period, parameters)
                amount = where(dependent, taxable, amount)
            total += max_(0, amount)
        return total
