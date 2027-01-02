from policyengine_us.model_api import *
from policyengine_us.tools.marital_units import couples_by_household
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.il.hfs._yearly_countable_income import (
    HBWD_TABLE_START,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)

# The same accounts as spm_unit_cash_assets.
CASH_ACCOUNTS = ("bank_account_assets", "stock_assets", "bond_assets")


def savings_with_spouse(person, year):
    """Count each person's accounts and a spouse's in the same SPM unit."""
    own = np.zeros(person.count, dtype=np.float64)
    for name in CASH_ACCOUNTS:
        own += person(name, year)

    first, second = co_resident_parent_indices(person, year)
    age = person("age", year)
    index = np.arange(person.count)

    def plausible(partner):
        # Only screen age-based guesses. Explicit spouses can be any age apart.
        related = (
            (first == partner)
            | (second == partner)
            | (first[partner] == index)
            | (second[partner] == index)
        )
        return ~related & (np.abs(age - age[partner]) < 16)

    couples = couples_by_household(person.simulation)
    if couples is not None:
        # Another household may have supplied marital units. Recover the
        # same spouse as in a single-household run, also on repeated axes.
        rows, from_ages = couples
        guessed = np.tile(from_ages, person.count // len(rows))
        spouse = np.tile(rows, person.count // len(rows))
        start = index // len(rows) * len(rows)
        partner = where(spouse >= 0, spouse + start, -1)
        unit = person.spm_unit.reference_entity.members_entity_id
        together = (partner >= 0) & (unit[partner] == unit)
        together &= ~guessed | plausible(partner)
        return own + where(together, own[partner], 0)

    marital_unit = person.marital_unit.reference_entity.members_entity_id
    guessed = person.marital_unit("is_couple_inferred_from_ages", year)
    total = np.zeros(person.count, dtype=np.float64)
    for row in group_member_indices(person.spm_unit):
        counted = (row >= 0) & (marital_unit[row] == marital_unit)
        counted &= (row == index) | ~guessed | plausible(row)
        total += where(counted, own[row], 0)
    return total


class il_hbwd_countable_assets(Variable):
    value_type = float
    dtype = np.float64
    unit = USD
    entity = Person
    label = "Illinois Health Benefits for Workers with Disabilities countable assets"
    definition_period = MONTH
    quantity_type = STOCK
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.381",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
        "https://hfs.illinois.gov/medicalprograms/hbwd/eligibility.html",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        # HBWD exempt assets per § 120.381:
        # - Primary residence (homestead)
        # - Personal effects and household goods
        # - One vehicle (full exemption if essential, $4,500 if not)
        # - Life insurance ≤$1,500
        # - Burial resources
        # - Retirement accounts inaccessible before age 59.5
        # - Medical savings accounts (26 USC 220)
        year = period.this_year
        cash_assets = person.spm_unit("spm_unit_cash_assets", year)
        if period.start >= HBWD_TABLE_START:
            # Section 120.510(a)(9), amended March 25, 2022, tests the
            # individual's assets. A unit total doesn't identify owners,
            # and the rule doesn't settle parental assets for minors.
            unit = person.spm_unit.reference_entity
            keep_unit = unit.project(reported(unit, "spm_unit_cash_assets", year)) | (
                person("age_in_month", period) < 18
            )
            cash_assets = where(
                keep_unit, cash_assets, savings_with_spouse(person, year)
            )

        # Household vehicle values don't identify the owner of each car.
        # § 120.381 and § 113.141 have identical vehicle exemption rules,
        # so using AABD vehicle calculation
        vehicle_value = person.spm_unit("il_aabd_countable_vehicle_value", period)
        # TODO: Implement homestead, retirement account, burial, and other exemptions
        # Whole cents, so that amounts adding up to the limit don't exceed it.
        return np.round(cash_assets + vehicle_value, 2)
