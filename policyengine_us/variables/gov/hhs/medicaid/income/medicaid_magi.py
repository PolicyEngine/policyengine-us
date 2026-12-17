from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_magi_person import (
    magi_additions,
)


def magi_household_income(tax_unit, period, parameters, family=None):
    """Add the MAGI of dependents who must file, restricting them to the ACA family when given."""
    person = tax_unit.members
    filer = person("is_aca_filer", period)
    total = tax_unit("adjusted_gross_income", period)
    # Computed AGI uses the IRS dependency flags. A partial set can put
    # a child on the return or omit an inferred filer. A supplied AGI
    # already represents the filers' return.
    on_return = ~person("is_tax_unit_dependent", period)
    if has_input_for_period(tax_unit.simulation, "adjusted_gross_income", period):
        on_return = filer
    extra = on_return & ~filer
    if extra.any():
        total = total - tax_unit.sum(
            extra * person("adjusted_gross_income_person", period)
        )

    # Inferred filers missing from AGI count even below the filing threshold.
    missing = filer & ~on_return
    if missing.any():
        total = total + tax_unit.sum(
            missing * person("medicaid_adjusted_gross_income_person", period)
        )
    total = total + tax_unit.sum(filer * magi_additions(person, period, parameters))

    dependents = ~filer
    if family is not None:
        dependents &= family
    if dependents.any():
        required = dependents & person("medicaid_person_is_required_to_file", period)
        if required.any():
            total = total + tax_unit.sum(
                required * person("medicaid_magi_person", period)
            )
    return max_(0, total)


class medicaid_magi(Variable):
    value_type = float
    entity = TaxUnit
    label = "Medicaid/CHIP/ACA-related Modified AGI"
    unit = USD
    documentation = (
        "The filers' AGI and additions, including inferred filers, plus "
        "each required dependent's signed medicaid_magi_person. A supplied "
        "return AGI or untaxed Social Security addition counts once. Only "
        "the combined total is floored at zero. "
        "Medicaid determines each applicant's household separately in "
        "medicaid_household_income under 42 CFR 435.603(d)."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_14_G",  # Medicaid law pointing to IRC
        "https://www.law.cornell.edu/uscode/text/26/36B#d_2",  # IRC defining income
        # PDF pages 1-2
        "https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol4/pdf/CFR-2024-title42-vol4-sec435-603.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        return magi_household_income(tax_unit, period, parameters)
