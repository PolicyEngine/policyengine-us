from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    magi_dependents,
    one_time_energy_relief,
)


def filer_social_security_addition(tax_unit, period, dependent):
    """Keep the return amount unless allocating dependents' benefits."""
    amount = tax_unit("tax_exempt_social_security", period)
    # The return includes every member's benefits but subtracts taxable
    # benefits only for filers. A filer's net repayment adds zero.
    benefits = tax_unit.sum(dependent * tax_unit.members("social_security", period))
    return where(tax_unit.any(dependent), max_(0, amount - benefits), amount)


def filer_social_security_addition_person(person, period, dependent):
    """Allocate the return's net addition in proportion to untaxed benefits."""
    untaxed = max_(
        0,
        person("social_security", period) - person("taxable_social_security", period),
    )
    amount = filer_social_security_addition(person.tax_unit, period, dependent)
    return amount * filer_share(person, period, untaxed)


def household_energy_relief(tax_unit, period, parameters, family, outside):
    """The energy relief that magi_household_income leaves out for a tax family.

    It covers the people whose income is in that total: the filers, and each
    dependent in the family who must file.
    """
    person = tax_unit.members
    relief = one_time_energy_relief(person, period, parameters)
    # The ACA's own filer test completes a joint return whose spouses have no
    # entered roles, whatever their ages. Adjusted gross income also counts
    # nondependents. Keep that fallback unless the entry rules them out.
    counted = person("is_aca_filer", period) | ~person("is_tax_unit_dependent", period)
    dependent = magi_dependents(person, period)
    if (dependent & (relief > 0)).any():
        required = person("medicaid_person_is_required_to_file", period)
        counted = counted | (dependent & required & family)
    return tax_unit.sum((counted & ~outside) * relief)


def signed_magi_household_income(
    tax_unit, period, parameters, family=None, additions=None
):
    """Combine the return and required dependents, before the zero floor.

    It leaves out Alaska's one-time energy relief (42 CFR 435.603(e)(1)).
    """
    person = tax_unit.members
    dependent = magi_dependents(person, period)
    medicaid_additions = parameters(period).gov.hhs.medicaid.income.modification
    if additions is None:
        additions = medicaid_additions
    total = tax_unit("adjusted_gross_income", period) + add(tax_unit, period, additions)
    relief = one_time_energy_relief(person, period, parameters)
    # irs_gross_income counts sources for everyone but dependents.
    total = total - tax_unit.sum(~person("is_tax_unit_dependent", period) * relief)

    if family is not None:
        # Where roles disagree, take out the interest only if the additions
        # list has it, and the benefits if the list has any Social Security.
        # The return's untaxed addition includes dependents' gross benefits.
        # Leave taxable benefits and supplied AGI in the starting total.
        outside = ~person("is_aca_filer", period) & ~family & ~dependent
        excluded = 0
        # Aggregate interest_income includes tax-exempt interest.
        if "tax_exempt_interest_income" in additions or "interest_income" in additions:
            excluded = person("tax_exempt_interest_income", period)
        if any("social_security" in name for name in additions):
            excluded = excluded + person("social_security", period)
        total = total - tax_unit.sum(outside * excluded)

    if dependent.any():
        # Remove all agreeing dependents' additions before adding back
        # the MAGI of those who must file and belong to the family.
        for name in additions:
            if name == "tax_exempt_social_security":
                filer_amount = filer_social_security_addition(
                    tax_unit, period, dependent
                )
                total = total + (filer_amount - tax_unit(name, period))
            elif person.entity.get_variable(
                name, check_existence=True
            ).entity.is_person:
                total = total - tax_unit.sum(dependent * person(name, period))

        required = dependent & person("medicaid_person_is_required_to_file", period)
        if family is not None:
            required = required & family
        if required.any():
            dependent_income = person("medicaid_magi_person", period)
            if (
                "tax_exempt_social_security" in medicaid_additions
                and "tax_exempt_social_security" not in additions
            ):
                dependent_income = dependent_income - person(
                    "dependent_tax_exempt_social_security", period
                )
            total = total + tax_unit.sum(required * dependent_income)
    return total


def magi_household_income(tax_unit, period, parameters, family=None, additions=None):
    """Floor the combined income at zero."""
    return max_(
        0,
        signed_magi_household_income(tax_unit, period, parameters, family, additions),
    )


class medicaid_magi(Variable):
    value_type = float
    entity = TaxUnit
    label = "Medicaid/CHIP-related Modified AGI"
    unit = USD
    documentation = (
        "The filers' modified AGI plus the signed MAGI of each dependent "
        "required to file, floored at zero after combining incomes. It leaves "
        "out Alaska's one-time energy relief, which aca_magi counts. Units "
        "with inconsistent tax roles keep the original return calculation. "
        "Medicaid determines each applicant's household separately in "
        "medicaid_household_income."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.603#d_2",
        "https://www.law.cornell.edu/cfr/text/42/435.603#e_1",
        "https://www.irs.gov/pub/irs-prior/i8962--2025.pdf#page=8",
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_14_G",  # Medicaid law pointing to IRC
        "https://www.law.cornell.edu/uscode/text/26/36B#d_2",  # IRC defining income
    )

    def formula(tax_unit, period, parameters):
        return magi_household_income(tax_unit, period, parameters)
