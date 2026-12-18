from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    magi_dependents,
)


def magi_household_income(tax_unit, period, parameters, family=None):
    """Combine the return and required dependents before the zero floor."""
    person = tax_unit.members
    dependent = magi_dependents(person, period)
    additions = parameters(period).gov.hhs.medicaid.income.modification
    total = tax_unit("adjusted_gross_income", period) + add(tax_unit, period, additions)

    # The original return includes all members' exempt interest and gross
    # Social Security. Remove these before counting a dependent's own MAGI.
    # Where roles disagree, preserve the original ACA exclusion alone.
    remove = dependent
    if family is not None:
        outside = ~person("is_aca_filer", period) & ~family
        remove = remove | outside
        dependent = dependent & family

    if remove.any():
        personal = 0
        for name in additions:
            if name == "tax_exempt_social_security":
                personal = personal + person("social_security", period)
            elif person.entity.get_variable(
                name, check_existence=True
            ).entity.is_person:
                personal = personal + person(name, period)
        total = total - tax_unit.sum(remove * personal)

    if dependent.any():
        required = dependent & person("medicaid_person_is_required_to_file", period)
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
        "The filers' modified AGI plus the signed MAGI of each dependent "
        "required to file, floored at zero after combining incomes. Units "
        "with inconsistent tax roles keep the original return calculation. "
        "Medicaid determines each applicant's household separately in "
        "medicaid_household_income."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.603#d_2",
        "https://www.irs.gov/pub/irs-prior/i8962--2025.pdf#page=8",
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_14_G",  # Medicaid law pointing to IRC
        "https://www.law.cornell.edu/uscode/text/26/36B#d_2",  # IRC defining income
    )

    def formula(tax_unit, period, parameters):
        return magi_household_income(tax_unit, period, parameters)
