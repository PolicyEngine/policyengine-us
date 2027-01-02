from policyengine_us.model_api import *


class ri_temporary_disability_insurance_excluded(Variable):
    value_type = bool
    entity = Person
    label = "Employment excluded from Rhode Island temporary disability insurance"
    documentation = (
        "Set true if all wages are outside Rhode Island TDI. This flag "
        "continues until changed. Set false when returning to covered work. "
        "For mixed coverage, enter the year's excluded wages in dollars. "
        "A nonnegative amount, including zero, overrides this flag for that year."
    )
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.RI
    reference = "https://webserver.rilegislature.gov/Statutes/TITLE28/28-39/28-39-3.htm"


class ri_temporary_disability_insurance_excluded_wages(Variable):
    value_type = float
    entity = Person
    label = "Wages excluded from Rhode Island temporary disability insurance"
    documentation = (
        "Enter the portion of this year's IRS employment income outside "
        "Rhode Island TDI. Include only excluded pay across all jobs. "
        "Enter zero if all pay is covered. A nonnegative amount overrides "
        "the all-jobs flag for this year only. A missing or negative amount "
        "leaves the flag in effect."
    )
    definition_period = YEAR
    unit = USD
    default_value = -1
    defined_for = StateCode.RI
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-39/28-39-3.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-39/28-39-3.1.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-39/28-39-3.2.htm",
    )


class ri_temporary_disability_insurance_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "Rhode Island temporary disability insurance taxable wages"
    documentation = (
        "Wages subject to Rhode Island temporary disability insurance "
        "contributions, following the income tax wage base."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.RI
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-40/28-40-1_28-40-1.htm"
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ri.tax.payroll.temporary_disability_insurance
        excluded = person("ri_temporary_disability_insurance_excluded", period)
        wages = person("irs_employment_income", period)
        name = "ri_temporary_disability_insurance_excluded_wages"
        amount = person(name, period)
        reported = has_input_for_period(person.simulation, name, period) & (amount >= 0)
        # Recover each input's cents before subtracting near the wage cap.
        covered = max_(wages.astype(float).round(2) - amount.astype(float).round(2), 0)
        taxable = where(reported, covered, where(excluded, 0, wages))
        return min_(taxable, p.taxable_wage_base)
