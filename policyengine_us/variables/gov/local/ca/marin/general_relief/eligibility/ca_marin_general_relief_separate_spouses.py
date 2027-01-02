from policyengine_us.model_api import *


def spouses_apart_from_july(spm_unit, period):
    """Two spouses here on one return, even with dependents elsewhere."""
    person = spm_unit.members
    year = period.this_year
    tax = person.tax_unit
    marital_id = person.marital_unit.reference_entity.members_entity_id
    tax_id = tax.reference_entity.members_entity_id
    return (
        (period.start.month >= 7)
        & (spm_unit.nb_persons() == 2)
        & (spm_unit.min(marital_id) == spm_unit.max(marital_id))
        & (spm_unit.min(tax_id) == spm_unit.max(tax_id))
        & spm_unit.all(person("is_tax_unit_head_or_spouse", year))
        & spm_unit.any(tax("eitc_spouses_lived_apart_last_six_months", year))
        & ~spm_unit.any(person("is_separated", year))
    )


def savings(person, year):
    return round_to_cents(
        add(person, year, ["bank_account_assets", "stock_assets", "bond_assets"])
    )


def monthly_income(person, year):
    income = person("ca_marin_general_relief_gross_income", year)
    return max_(income.astype(np.float64), 0) / MONTHS_IN_YEAR


class ca_marin_general_relief_separate_spouses(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    defined_for = "in_marin"
    label = "Marin County General Relief spouses with separate resident cases"
    reference = "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=20"

    def formula(spm_unit, period, parameters):
        # Sections 4.6 and 4.7.3. Do not assign a shared balance, vehicle
        # or deduction to either spouse without individual amounts.
        year = period.this_year
        person = spm_unit.members
        apart = spouses_apart_from_july(spm_unit, period)
        if not apart.any():
            return apart
        cash = spm_unit("spm_unit_cash_assets", year)
        net = spm_unit("ca_marin_general_relief_net_income", year)
        gross = spm_unit.sum(monthly_income(person, year)) * MONTHS_IN_YEAR
        # A total entered for another unit can leave a default zero here.
        # Use the personal balances unless a positive total is unallocated.
        assigned = round_to_cents(spm_unit.sum(savings(person, year)))
        return (
            apart
            & ((cash == 0) | (assigned == round_to_cents(cash)))
            & (round_to_cents(gross) == round_to_cents(net))
            & (spm_unit("ca_marin_general_relief_countable_vehicle_value", year) == 0)
            & spm_unit.all(person("ca_marin_general_relief_eligible_person", period))
            & ~spm_unit.any(person("is_incarcerated", period))
        )
