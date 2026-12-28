from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_magi import (
    magi_household_income,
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
        "the tax family. Add signed income from linked required filers "
        "before flooring the combined total at zero."
    )

    def formula(tax_unit, period, parameters):
        own = own_aca_magi(tax_unit, period, parameters)
        if not tax_unit("aca_dependents_in_other_tax_units", period).any():
            return own
        brought = tax_unit("aca_magi_of_dependents_in_other_tax_units", period)
        # Recover losses only where a positive addition could offset them.
        recover = (own == 0) & (brought > 0)
        if recover.any():
            family = tax_unit.members("is_aca_tax_family_member", period)
            signed = magi_household_income(
                tax_unit, period, parameters, family, floor=False
            )
            own = where(recover, min_(signed, 0), own)
        return where(brought != 0, max_(0, own + brought), own)


def own_aca_magi(tax_unit, period, parameters):
    """Income of the tax family members listed on this return."""
    person = tax_unit.members
    dependent = ~person("is_aca_filer", period)
    family = person("is_aca_tax_family_member", period)
    needs_exclusion = tax_unit.any(dependent & ~family)
    medicaid_magi = tax_unit("medicaid_magi", period)
    if not needs_exclusion.any():
        return medicaid_magi
    return where(
        needs_exclusion,
        magi_household_income(tax_unit, period, parameters, family),
        medicaid_magi,
    )
