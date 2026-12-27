from policyengine_us.model_api import *


def retirement_birth_year(person, period):
    birth_year = person("birth_year", period)
    # Core fills omitted birth years with zero when any person supplies one.
    entered_birth_year = (birth_year != 0) & has_input_for_period(
        person.simulation, "birth_year", period
    )
    age_based_birth_year = period.start.year - person("age", period)
    return where(
        entered_birth_year, birth_year, age_based_birth_year
    ), entered_birth_year


class ri_retirement_income_subtraction_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the Rhode Island retirement income subtraction"
    definition_period = YEAR
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE44/44-30/44-II/44-30-12.htm"
    )
    defined_for = StateCode.RI

    def formula(tax_unit, period, parameters):
        income = tax_unit("adjusted_gross_income", period)
        filing_status = tax_unit("filing_status", period)
        older_spouse_birth_year = tax_unit("older_spouse_birth_year", period)

        p_tri = parameters(
            period
        ).gov.states.ri.tax.income.agi.subtractions.taxable_retirement_income
        person = tax_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        birth_year, entered_birth_year = retirement_birth_year(person, period)
        # Preserve the older-spouse test when neither filer supplies a birth year.
        age_eligible = where(
            tax_unit.any(head_or_spouse & entered_birth_year),
            tax_unit.any(head_or_spouse & (birth_year <= p_tri.birth_year)),
            older_spouse_birth_year <= p_tri.birth_year,
        )
        income_eligible = income < p_tri.income_limit[filing_status]

        return age_eligible & income_eligible
