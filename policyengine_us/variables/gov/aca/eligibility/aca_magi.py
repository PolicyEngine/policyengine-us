from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_magi import (
    household_energy_relief,
    signed_magi_household_income,
)


class aca_magi(Variable):
    value_type = float
    entity = TaxUnit
    label = "ACA-related modified AGI for this tax unit"
    definition_period = YEAR
    unit = USD
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/36B#d_2",
        "https://www.law.cornell.edu/cfr/text/26/1.36B-1#e_1",
    )
    documentation = (
        "Household income for the premium tax credit (IRC 36B(d)(2), 26 CFR "
        "1.36B-1(e)(1)): the taxpayer's modified AGI, both spouses' on a "
        "joint return, plus the modified AGI of other tax family members "
        "required to file. Use medicaid_magi unless a dependent falls outside "
        "the tax family, including a listed dependent claimed by another "
        "known tax unit. Exclude that dependent before flooring the total at "
        "zero. Then add the Alaska energy relief that medicaid_magi leaves "
        "out, for the filers and for each dependent in the tax family who "
        "must file. A supplied medicaid_magi should leave that relief out too. "
        "Where a dependent falls outside the tax family, it loses only the "
        "income entered for that dependent. On a complete joint return an adult "
        "nonfiler explicitly entered as a nondependent contributes neither "
        "Alaska payment. A blank answer cannot establish that exclusion. "
        "This adjustment does not remove other income or unpack supplied totals. "
        "Use HEAD and DEPENDENT tax_unit_role_input values for a filer and "
        "supported partner who qualifies as a dependent ($57,000 of wages "
        "gives $58,200 in 2026). Give an independent 25-year-old earning "
        "$4,200 a separate tax unit ($5,400 including Alaska payments, above "
        "the $5,300 qualifying relative limit). Enter a $2,000 business loss "
        "behind a zero medicaid_magi so it can absorb the relief. A zero "
        "alone leaves $298.17 in 2024 or $200 in 2026. "
        "Last, add signed income from linked "
        "required filers, with their relief, before flooring the combined "
        "total at zero."
    )

    def formula(tax_unit, period, parameters):
        own = own_aca_magi(tax_unit, period, parameters)
        if not tax_unit("aca_dependents_in_other_tax_units", period).any():
            return own
        brought = tax_unit("aca_magi_of_dependents_in_other_tax_units", period)
        # Recover losses only where a positive addition could offset them.
        recover = (own == 0) & (brought > 0)
        if recover.any():
            family = listed_family(tax_unit.members, period)
            relief, dividend = alaska_payments(tax_unit, period, parameters)
            signed = (
                signed_magi_household_income(tax_unit, period, parameters, family)
                - dividend
                + relief
            )
            own = where(recover, min_(signed, 0), own)
        return where(brought != 0, max_(0, own + brought), own)


def listed_family(person, period):
    """Tax family members on this return, without those claimed on another one."""
    return person("is_aca_tax_family_member", period) & ~person(
        "is_aca_dependent_claimed_elsewhere", period
    )


def alaska_payments(tax_unit, period, parameters):
    """The energy relief to add, and the outsiders' dividend to take off."""
    person = tax_unit.members
    dependent = ~person("is_aca_filer", period)
    family = listed_family(person, period)
    # IRC 36B(d)(2) and 26 CFR 1.36B-1(d), (e). An inferred false
    # alone cannot distinguish an outsider from a family member.
    outside = person("aca_nondependent_entered", period) & dependent
    if outside.any():
        status = tax_unit("filing_status", period)
        roles = person("is_tax_unit_head_or_spouse", period)
        complete = (status == status.possible_values.JOINT) & (
            tax_unit.sum(roles & ~dependent) == 2
        )
        outside = (
            outside
            & person.tax_unit.project(complete)
            & ~roles
            & ~person("is_tax_unit_dependent", period)
            & (person("age", period) >= 18)
        )

    # The year's modified AGI includes Alaska's one-time energy relief.
    relief = household_energy_relief(tax_unit, period, parameters, family, outside)
    dividend = tax_unit.empty_array()
    if (
        outside.any()
        and "ak_permanent_fund_dividend"
        in parameters(period).gov.irs.gross_income.sources
    ):
        dividend = tax_unit.sum(
            outside * max_(0, person("ak_permanent_fund_dividend", period))
        )
    return relief, dividend


def own_aca_magi(tax_unit, period, parameters):
    """Income of the tax family members listed on this return."""
    person = tax_unit.members
    dependent = ~person("is_aca_filer", period)
    family = listed_family(person, period)
    needs_exclusion = tax_unit.any(dependent & ~family)
    income = tax_unit("medicaid_magi", period)
    if needs_exclusion.any():
        own = signed_magi_household_income(tax_unit, period, parameters, family)
        # A supplied total loses only what the excluded dependents added.
        listed = signed_magi_household_income(tax_unit, period, parameters)
        supplied = tax_unit("aca_base_income_entered", period)
        own = where(supplied, income - (listed - own), own)
        income = where(needs_exclusion, max_(0, own), income)

    relief, dividend = alaska_payments(tax_unit, period, parameters)
    if not relief.any() and not dividend.any():
        return income
    # At the zero floor, a loss may first absorb some or all of the relief.
    signed_income = (
        signed_magi_household_income(tax_unit, period, parameters, family) - dividend
    )
    if dividend.any():
        # Only calculated bases contain the outsider's dividend by construction.
        recalculate = (dividend > 0) & ~tax_unit("aca_base_income_entered", period)
        income = where(recalculate, max_(0, signed_income), income)
    above_zero = min_(relief, max_(0, signed_income + relief))
    return income + where(income > 0, relief, above_zero)
