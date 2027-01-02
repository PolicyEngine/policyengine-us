from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.person.tax_filer_provides_over_half_of_support import (
    tax_filer_provides_over_half_of_support,
)
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES,
    dependent_uc_exclusion,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    amount_in_whole_cents,
    dependent_income_and_deductions,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_social_security import (
    dependent_taxable_social_security_amount,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.taxable_dependent_care_benefits import (
    dependent_line_1e,
)
from policyengine_us.variables.household.expense.retirement._ira_supplied_contributions import (
    supplied_amount,
)


def entered_care_benefits(person, period, parameters):
    # IRC 129: use only a supplied taxable amount or Form 2441 line 26.
    # Computing the exclusion here would depend on this very test.
    name = "taxable_dependent_care_benefits"
    if name not in parameters(period).gov.irs.gross_income.sources:
        return person.filled_array(0.0)
    amount = supplied_amount(person, name, period)
    if amount is None:
        amount = person("taxable_dependent_care_benefits_reported", period)
    return max_(0, amount)


def relative_income_near_limit(
    person, period, parameters, benefits, disabled, new_york
):
    """Rebuild positive income before losses, using net income only for IRC 86."""

    def cents(name):
        return amount_in_whole_cents(person, period, parameters, name)

    sources = parameters(period).gov.irs.gross_income.sources
    gross = np.round(np.float64(benefits), 2)
    for source in sources:
        for component in DEPENDENT_GROSS_INCOME_SOURCE_OVERRIDES.get(source, [source]):
            gross = gross + max_(0, cents(component))

    # New York restores both the charitable deduction and the IRC 85(c)
    # exclusion. Keep full compensation in the separate IRC 86 calculation.
    if not new_york:
        gross = gross - np.round(
            np.float64(dependent_uc_exclusion(person, period, parameters)), 2
        )

    if "capital_gains" in sources:
        gains = max_(0, cents("long_term_capital_gains")) + max_(
            0, cents("short_term_capital_gains")
        )
        gross = gross + max_(gains, cents("capital_gains"))

    if "taxable_social_security" in sources:
        income, deductions = dependent_income_and_deductions(
            person, period, parameters, whole_cents=True
        )
        # IRC 86 still uses the dependent's own line 1e, as in dependent_taxable_ss_magi.
        magi = income + dependent_line_1e(person, period, parameters)
        for deduction in deductions:
            if new_york and deduction == "dependent_charitable_contributions_ald":
                continue
            magi = magi - cents(deduction)
        magi = magi + cents("tax_exempt_interest_income")
        gross = gross + dependent_taxable_social_security_amount(
            person, period, parameters, magi, whole_cents=True
        )

    excluded = max_(
        0, min_(cents("sheltered_workshop_pay"), cents("irs_employment_income"))
    )
    return gross - where(disabled, excluded, 0)


def meets_qualifying_relative_income_test(
    person,
    period,
    parameters,
    gross_income,
    income_limit,
    *,
    new_york=False,
    includes_care_benefits=False,
):
    # IRC 152(d)(4) excludes only wages included in this income test.
    disabled = person("is_permanently_and_totally_disabled", period)
    workshop_pay = person("sheltered_workshop_pay", period)
    wages = person("irs_employment_income", period)
    excluded = where(disabled, max_(0, min_(workshop_pay, wages)), 0)
    entered_total = has_input_for_period(
        person.simulation, "dependent_gross_income", period
    )
    benefits = 0 if entered_total else entered_care_benefits(person, period, parameters)
    # Sums of float32 amounts can fall just short of an exact tie.
    tolerance = min_(2 * np.spacing(np.float32(income_limit)), 0.005)
    # A filer's irs_gross_income holds the taxable benefits already.
    added = 0 if includes_care_benefits else benefits
    stored = gross_income + added - excluded
    difference = stored - income_limit
    passes = difference < -tolerance
    near = np.abs(difference) < 0.05
    # Rebuilding from individual sources would discard entered IRC 86 amounts.
    if (
        entered_total
        or not near.any()
        or has_input_for_period(
            person.simulation, "dependent_taxable_social_security", period
        )
        or has_input_for_period(person.simulation, "dependent_taxable_ss_magi", period)
    ):
        return passes

    precise = relative_income_near_limit(
        person, period, parameters, benefits, disabled, new_york
    )
    # Discard only binary arithmetic noise. IRC 86 can produce fractions
    # of a cent, so rounding to cents would reject valid relatives.
    use_precise = near & (np.round(np.abs(precise - stored), 9) < 0.05)
    return where(use_precise, np.round(precise - income_limit, 9) < 0, passes)


class is_qualifying_relative_dependent(Variable):
    value_type = bool
    entity = Person
    label = "Is a qualifying relative dependent"
    documentation = """
    A qualifying relative is a dependent under IRC 152(d). Requirements:
    1. Relationship test (related to the taxpayer, or lives with them all
       year as a member of the household)
    2. Gross income below the threshold
    3. Support test (the taxpayer provides over half of the person's support,
       or claims them under a multiple support agreement)
    4. Not a qualifying child of anyone (per IRC 152(d)(1)(D))
    """
    definition_period = YEAR
    reference = [
        "https://uscode.house.gov/us/usc/t26/s152/#d",
        "https://www.irs.gov/publications/p501",
    ]

    def formula(person, period, parameters):
        is_dependent = person("is_tax_unit_dependent", period)
        return is_dependent & meets_qualifying_relative_tests(
            person, period, parameters
        )


def meets_qualifying_relative_tests(person, period, parameters):
    """IRC 152(d) conditions independent of the recorded dependent flag."""
    # Per IRC 152(d)(1)(D), cannot be a qualifying child of anyone.
    not_qualifying_child = ~person("is_irs_qualifying_child", period)

    # IRC 152(d)(2)(A)-(G) lists relatives, who can live anywhere.
    # Anyone else must share the filer's household for the whole year
    # (IRC 152(d)(2)(H)), so for more than half of it too.
    lived_with_filer_all_year = person(
        "lived_with_tax_filer_all_year", period
    ) & person("eitc_child_lived_with_taxpayer_more_than_half_year", period)
    meets_relationship_test = (
        person("is_related_to_head_or_spouse", period) | lived_with_filer_all_year
    )

    # Gross income must be below the exemption amount per
    # IRC 152(d)(1)(B), which references IRC 151(d).
    gross_income = person("dependent_gross_income", period)
    income_limit = parameters(period).gov.irs.income.exemption.amount
    meets_income_test = meets_qualifying_relative_income_test(
        person, period, parameters, gross_income, income_limit
    )

    # IRC 152(d)(1)(C), which a multiple support agreement satisfies
    # under IRC 152(d)(3).
    name = "tax_filer_provides_over_half_of_support"
    over_half = person(name, period)
    entered = reported(person, name, period)
    if entered.any() and not entered.all():
        # A partial override fills blank rows with True. Restore the support
        # calculation for those people while preserving each explicit answer.
        calculated = tax_filer_provides_over_half_of_support.formula(
            person, period, parameters
        )
        over_half = where(entered, over_half, calculated)
    meets_support_test = over_half | person(
        "is_claimed_under_multiple_support_agreement", period
    )

    return (
        not_qualifying_child
        & meets_relationship_test
        & meets_income_test
        & meets_support_test
    )


def unclaimable_unrelated_person(person, period, parameters):
    # A missing dependent flag alone does not rule out a qualifying relative.
    unrelated = unrelated_nonfiler(person, period)
    if not unrelated.any():
        return unrelated
    return unrelated & ~meets_qualifying_relative_tests(person, period, parameters)
