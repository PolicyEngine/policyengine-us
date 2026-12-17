from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    with_magi_roles,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_magi_person import (
    magi_additions,
)


def magi_household_income(tax_unit, period, parameters, family=None):
    """Add the MAGI of dependents who must file, restricting them to the ACA family when given."""
    person = tax_unit.members
    filer = person("is_aca_filer", period)
    # The filers' return, under the same roles as each member's MAGI. A
    # supplied AGI or return addition already describes that return.
    roles = with_magi_roles(person, period)
    total = roles.simulation.populations["tax_unit"]("adjusted_gross_income", period)
    total = total + tax_unit.sum(filer * magi_additions(roles, period, parameters))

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
