from policyengine_us.model_api import *


class ri_employee_temporary_disability_insurance_contribution(Variable):
    value_type = float
    entity = Person
    label = "Rhode Island employee temporary disability insurance contribution"
    documentation = "Employee-side Rhode Island TDI contribution, which also funds TCI."
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.RI
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-40/28-40-2.1.htm"
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ri.tax.payroll.temporary_disability_insurance
        age = person("age", period)
        minor = p.minor_exemption
        exempt = (age >= minor.lower_age) & (age < minor.upper_age)
        wages = person("ri_temporary_disability_insurance_taxable_wages", period)
        return where(exempt, 0, p.employee_rate * wages)
