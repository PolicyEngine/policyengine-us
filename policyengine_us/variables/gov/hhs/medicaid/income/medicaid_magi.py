from policyengine_us.model_api import *


def magi_household_income(tax_unit, period, parameters, counted_dependents, filers):
    """Combine the return's MAGI and selected dependents' MAGI before flooring."""
    additions = parameters(period).gov.hhs.medicaid.income.modification
    person = tax_unit.members
    return_magi = tax_unit("adjusted_gross_income", period)
    person_additions = 0
    for addition in additions:
        variable = tax_unit.entity.get_variable(addition, check_existence=True)
        if variable.entity.is_person:
            person_additions = person_additions + person(addition, period)
        else:
            return_magi = return_magi + add(tax_unit, period, [addition])
    return_magi = return_magi + tax_unit.sum(filers * person_additions)
    dependent_magi = (
        person("medicaid_adjusted_gross_income_person", period) + person_additions
    )
    return return_magi + tax_unit.sum(counted_dependents * dependent_magi)


class medicaid_magi(Variable):
    value_type = float
    entity = TaxUnit
    label = "Medicaid/CHIP/ACA-related Modified AGI"
    unit = USD
    documentation = (
        "Medicaid/CHIP/ACA-related household income for this tax unit: the "
        "modified AGI of the head and spouse, plus the modified AGI of each "
        "tax unit dependent who is required to file a return "
        "(medicaid_person_is_required_to_file), floored at zero. A dependent "
        "who is not required to file adds nothing, whether or not they file, "
        "so their tax-exempt interest and Social Security, such as a child's "
        "survivor benefits, stay out. Social Security counts toward that "
        "filing requirement only to the extent it is taxable."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_14_G",  # Medicaid law pointing to IRC
        "https://www.law.cornell.edu/uscode/text/26/36B#d_2",  # IRC defining income
        "https://www.ecfr.gov/current/title-26/section-1.36B-1#p-1.36B-1(e)(1)",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(2)",
        # Instructions for Form 8962 (2025), Worksheet 1-2 and line 3.
        "https://www.irs.gov/pub/irs-prior/i8962--2025.pdf#page=8",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        dependent = person("is_tax_unit_dependent", period)
        required_to_file = person("medicaid_person_is_required_to_file", period)
        income = magi_household_income(
            tax_unit, period, parameters, dependent & required_to_file, ~dependent
        )
        return max_(0, income)
