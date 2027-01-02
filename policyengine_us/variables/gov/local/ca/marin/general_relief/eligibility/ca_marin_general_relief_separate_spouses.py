from policyengine_us.model_api import *


def separate_applicants(spm_unit, period):
    """Two resident cases on one return under sections 4.6.1 and 4.6.3."""
    person = spm_unit.members
    year = period.this_year
    tax = person.tax_unit
    marital_id = person.marital_unit.reference_entity.members_entity_id
    tax_id = tax.reference_entity.members_entity_id
    same_marriage = spm_unit.min(marital_id) == spm_unit.max(marital_id)
    july = spm_unit.any(tax("eitc_spouses_lived_apart_last_six_months", year))
    confirmed = spm_unit.all(person("is_separated", year))
    # Personal separation suppresses the inferred tax spouse. The dated
    # residence entry still determines which months the spouses live apart.
    apart = where(july, period.start.month >= 7, confirmed)
    inferred = ~spm_unit.any(tax("tax_unit_roles_supplied", year))
    filers = spm_unit.all(person("is_tax_unit_head_or_spouse", year))
    unmarried = spm_unit.all(person.marital_unit.nb_persons() == 1) & inferred
    return (
        (spm_unit.nb_persons() == 2)
        & (spm_unit.min(tax_id) == spm_unit.max(tax_id))
        & (
            (same_marriage & apart & (filers | (confirmed & inferred)))
            | (unmarried & filers)
        )
    )


def savings(person, year):
    return round_to_cents(
        add(person, year, ["bank_account_assets", "stock_assets", "bond_assets"])
    )


def monthly_income(person, year):
    gross = person("ca_marin_general_relief_gross_income", year).astype(np.float64)
    wages = person("employment_income", year) > 0
    sole_earner = wages & (person.spm_unit.sum(wages) == 1)
    withheld = person.spm_unit("spm_unit_paycheck_withholdings", year)
    return max_(gross - where(sole_earner, withheld, 0), 0) / MONTHS_IN_YEAR


class ca_marin_general_relief_separate_spouses(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    defined_for = "in_marin"
    label = "Marin County General Relief applicants with separate resident cases"
    reference = "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=20"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        person = spm_unit.members
        apart = separate_applicants(spm_unit, period)
        if not apart.any():
            return apart
        cash = spm_unit("spm_unit_cash_assets", year)
        # Keep the pooled grant when a combined balance is the only
        # information available. A total cannot erase individual entries.
        identified = spm_unit.any(
            (savings(person, year) > 0)
            | (person("personal_property", year) > 0)
            | (person("ca_marin_general_relief_gross_income", year) > 0)
        )
        p = parameters(period).gov.local.ca.marin.general_relief.eligibility
        return (
            apart
            & ((cash == 0) | identified)
            & spm_unit.all(person("age_in_month", period) >= p.age_threshold)
            & spm_unit.all(person("ca_marin_general_relief_eligible_person", period))
            & ~spm_unit.any(person("is_incarcerated", period))
        )
