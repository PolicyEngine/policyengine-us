from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.pa.tax.property.property_tax_or_rent_rebate.pa_property_tax_or_rent_rebate_income import (
    _cents,
)
from policyengine_us.variables.gov.states.pa.tax.property.property_tax_or_rent_rebate.pa_property_tax_or_rent_rebate_claimant_eligible import (
    _personal_exception,
    _separate_spouses,
)


def _rent_balance(rent, assistance_rent, months):
    return where(
        assistance_rent >= 0,
        max_(0, rent - assistance_rent),
        rent * (MONTHS_IN_YEAR - months) / MONTHS_IN_YEAR,
    )


def _shared_claim(tax_unit, period, parameters):
    person = tax_unit.members
    unit = person.marital_unit
    pair = _separate_spouses(person, period)
    taxes = add(tax_unit, period, ["real_estate_taxes"])
    if not np.any(pair):
        return pair, ~pair, 0, taxes

    p = parameters(period).gov.states.pa.tax.property.property_tax_or_rent_rebate
    income = person.tax_unit("pa_property_tax_or_rent_rebate_income", period)
    same_income = unit.min(income) == unit.max(income)
    age = person("age", period.this_year)
    individual = (age >= p.age_threshold) | _personal_exception(person, period, p)
    # PA-1000 Schedule F (pp. 11 and 24) and 61 Pa. Code §401.54 exclude
    # the shares of other adults who don't themselves qualify as claimants.
    # The section counts only members of the claimant's household.
    head = person("is_tax_unit_head", period)
    home = person.household.reference_entity.members_entity_id
    at_home = home == person.tax_unit.max(where(head, home, -1))
    included = head | (((age < 18) | individual) & at_home)
    own_rent = tax_unit.project(tax_unit.sum(included * person("rent", period)))
    own_tax = tax_unit.project(
        tax_unit.sum(included * person("real_estate_taxes", period))
    )
    combined_tax = unit.sum(own_tax)
    months = np.clip(
        person("pa_property_tax_or_rent_rebate_public_assistance_months", period),
        0,
        MONTHS_IN_YEAR,
    )
    line_three = person(
        "pa_property_tax_or_rent_rebate_rent_paid_in_public_assistance_months", period
    )
    balance = where(
        months < MONTHS_IN_YEAR,
        _rent_balance(unit.sum(own_rent), line_three, months),
        0,
    )
    candidate = (
        pair
        & (income <= p.income_limit)
        & person("pa_property_tax_or_rent_rebate_claimant_eligible", period)
        & (
            ((balance > 0) & (_cents(income) <= p.rent_income_limit))
            | (combined_tax > 0)
        )
    )
    chosen = candidate & person(
        "pa_property_tax_or_rent_rebate_designated_claimant", period
    )
    unique = unit.sum(chosen) == 1
    # Different incomes can make the election material. Without a unique
    # claimant, leave those returns on their original individual basis.
    shared = pair & (same_income | (unit.sum(candidate) == 1) | unique)
    # Section 1305(d)(2) lets the spouses choose, or else the Department
    # (61 Pa. Code §401.41). When nobody is named at equal income, the
    # model assumes the spouse with the larger Schedule D balance.
    # Book that single claim to the sole eligible payer, then the first
    # listed eligible head for a tie. No comparison of rebate amounts.
    payer = candidate & ((own_rent > 0) | (own_tax > 0))
    first = unit.reference_entity.members_position == 0
    carrier = where(
        unique,
        chosen,
        where(
            unit.sum(payer) == 1,
            payer,
            candidate & (first | (unit.sum(candidate) == 1)),
        ),
    )
    rent = where(same_income & ~unique, unit.max(where(candidate, balance, 0)), balance)
    # Never choose between different incomes by applying the cap. Pending
    # an election, each return uses its own age and its own expenses.
    allowed = where(shared, carrier, ~pair | individual)
    claim_tax = where(shared, combined_tax, tax_unit.project(taxes))
    property_tax = where(
        tax_unit.any(pair),
        tax_unit.sum(pair * allowed * claim_tax),
        taxes,
    )
    return shared, allowed, rent, property_tax


class pa_property_tax_or_rent_rebate_countable_rent(Variable):
    value_type = float
    entity = TaxUnit
    label = "Rent counted for the Pennsylvania Property Tax/Rent Rebate"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.PA
    documentation = (
        "Schedule D excludes rent paid during the claimant's cash public "
        "assistance months, which exclude SSI and Pennsylvania's SSP. "
        "The model spreads annual rent evenly unless the claimant enters "
        "pa_property_tax_or_rent_rebate_rent_paid_in_public_assistance_months."
    )
    reference = (
        # Taxpayer Relief Act, section 1304(c)(2)
        "https://www.legis.state.pa.us/WU01/LI/LI/US/HTM/2006/1/0001..HTM",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "2025_pa-1000_inst.pdf#page=22",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "dfo-03.pdf#page=54",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        months = np.clip(
            person("pa_property_tax_or_rent_rebate_public_assistance_months", period),
            0,
            MONTHS_IN_YEAR,
        )
        claimant_eligible = person(
            "pa_property_tax_or_rent_rebate_claimant_eligible", period
        )
        rent = tax_unit.project(add(tax_unit, period, ["rent"]))
        assistance_rent = person(
            "pa_property_tax_or_rent_rebate_rent_paid_in_public_assistance_months",
            period,
        )
        countable_rent = _rent_balance(rent, assistance_rent, months)
        shared, allowed, balance, _ = _shared_claim(tax_unit, period, parameters)
        # A shared balance already accounts for the claimant's assistance
        # months, which can differ from those of the spouse carrying it.
        can_claim = claimant_eligible & (shared | (months < MONTHS_IN_YEAR))
        claimed_rent = tax_unit.max(
            where(allowed & can_claim, where(shared, balance, countable_rent), 0)
        )
        p = parameters(period).gov.states.pa.tax.property.property_tax_or_rent_rebate
        income = tax_unit("pa_property_tax_or_rent_rebate_income", period)
        return where(_cents(income) <= p.rent_income_limit, claimed_rent, 0)
