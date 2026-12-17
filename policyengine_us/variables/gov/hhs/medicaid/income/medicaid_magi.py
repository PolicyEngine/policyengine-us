from policyengine_us.model_api import *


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

    dependents = ~filer
    if family is not None:
        dependents &= family
    included = filer
    if dependents.any():
        included = filer | (
            dependents & person("medicaid_person_is_required_to_file", period)
        )
    # Inferred filers missing from AGI count even below the filing threshold.
    own_return = included & ~(filer & on_return)
    if own_return.any():
        total = total + tax_unit.sum(
            own_return * person("medicaid_adjusted_gross_income_person", period)
        )
    # Add each person's own adjustments and each return-level amount once.
    for name in parameters(period).gov.hhs.medicaid.income.modification:
        variable = tax_unit.entity.get_variable(name, check_existence=True)
        if variable.entity.is_person:
            total = total + tax_unit.sum(included * person(name, period))
        else:
            total = total + tax_unit(name, period)
    return max_(0, total)


class medicaid_magi(Variable):
    value_type = float
    entity = TaxUnit
    label = "Medicaid/CHIP/ACA-related Modified AGI"
    unit = USD
    documentation = (
        "The filers' modified AGI, including inferred filers, plus the modified "
        "AGI of each other tax unit member required to file. Each person's "
        "income counts once even with incomplete tax unit roles. The total "
        "is floored at zero. "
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
