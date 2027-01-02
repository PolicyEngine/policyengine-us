from policyengine_us.model_api import *


def unmarried_cases(spm_unit, period, parameters):
    """Section II.N counts the claimant's resources until section 4.6 applies."""
    if period.start < (2025, 7, 1):
        return np.zeros(spm_unit.count, dtype=bool)
    age = parameters(
        period
    ).gov.local.ca.marin.general_relief.eligibility.separate_case_age
    person = spm_unit.members
    year = period.this_year
    tax = person.tax_unit
    tax_id = tax.reference_entity.members_entity_id
    return (
        (spm_unit.nb_persons() == 2)
        & (spm_unit.min(tax_id) == spm_unit.max(tax_id))
        & spm_unit.all(person.marital_unit.nb_persons() == 1)
        & ~spm_unit.any(tax("tax_unit_roles_supplied", year))
        & spm_unit.all(person("is_tax_unit_head_or_spouse", year))
        & spm_unit.all(
            person("is_tax_unit_head", year) | (person("age_in_month", period) >= age)
        )
    )


def separate_applicants(spm_unit, period, parameters):
    """Two resident cases on one return under sections 4.6.1 and 4.6.3."""
    person = spm_unit.members
    year = period.this_year
    tax = person.tax_unit
    marital_id = person.marital_unit.reference_entity.members_entity_id
    tax_id = tax.reference_entity.members_entity_id
    same_marriage = spm_unit.min(marital_id) == spm_unit.max(marital_id)
    july = spm_unit.any(tax("eitc_spouses_lived_apart_last_six_months", year))
    decree = spm_unit.any(person("is_separated_under_decree", year))
    confirmed = spm_unit.all(person("is_separated", year)) | decree
    # Under section 4.6.2, confirmed separation applies all year even
    # when the six-month indicator is also true.
    apart = confirmed | (july & (period.start.month >= 7))
    inferred = ~spm_unit.any(tax("tax_unit_roles_supplied", year))
    filers = spm_unit.all(person("is_tax_unit_head_or_spouse", year))
    return (
        (spm_unit.nb_persons() == 2)
        & (spm_unit.min(tax_id) == spm_unit.max(tax_id))
        & (
            (same_marriage & apart & (filers | (confirmed & inferred)))
            | unmarried_cases(spm_unit, period, parameters)
        )
    )


def savings(person, year):
    return round_to_cents(
        add(person, year, ["bank_account_assets", "stock_assets", "bond_assets"])
    )


def monthly_income(person, year):
    gross = person("ca_marin_general_relief_gross_income", year).astype(np.float64)
    wages = max_(person("employment_income", year).astype(np.float64), 0)
    total = person.spm_unit.sum(wages)
    withheld = person.spm_unit("spm_unit_paycheck_withholdings", year)
    deduction = withheld * wages / where(total > 0, total, 1)
    return max_(gross - deduction, 0) / MONTHS_IN_YEAR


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
        apart = separate_applicants(spm_unit, period, parameters)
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
