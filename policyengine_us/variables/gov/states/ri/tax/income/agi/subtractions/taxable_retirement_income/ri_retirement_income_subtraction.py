from policyengine_us.model_api import *


class ri_retirement_income_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Rhode Island retirement income subtraction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE44/44-30/44-II/44-30-12.htm",
        "https://tax.ri.gov/sites/g/files/xkgbur541/files/2025-12/2025%201040R%20Instructions%20122025.pdf#page=10",
        "https://tax.ri.gov/sites/g/files/xkgbur541/files/2026-02/PUB_2026-01_Retirement_Income_Guide.pdf#page=12",
    )
    defined_for = "ri_retirement_income_subtraction_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.ri.tax.income.agi.subtractions.taxable_retirement_income
        person = tax_unit.members
        retirement_income = add(person, period, p.sources)
        # Military pensions deducted under the separate military subtraction
        # cannot also use the general pension exclusion. Other survivor
        # annuities remain eligible for the general age and income rules.
        military_subtraction = person("ri_military_retirement_subtraction", period)
        retirement_income = max_(retirement_income - military_subtraction, 0)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        # R.I. Gen. Laws 44-30-12(c)(9)(i)(B) applies the age test to each
        # spouse. The RI-1040 worksheet has separate columns for each filer.
        birth_year = person("birth_year", period)
        # Core stores zero for a birth year omitted from a partial input.
        age_based_birth_year = period.start.year - person("age", period)
        birth_year = where(birth_year == 0, age_based_birth_year, birth_year)
        age_eligible = birth_year <= p.birth_year
        # Cap applies per person, not per tax unit
        capped_per_person = (
            min_(retirement_income, p.cap) * head_or_spouse * age_eligible
        )
        return tax_unit.sum(capped_per_person)
