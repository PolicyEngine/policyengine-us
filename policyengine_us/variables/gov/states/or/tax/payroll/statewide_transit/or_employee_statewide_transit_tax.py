from policyengine_us.model_api import *


class or_employee_statewide_transit_tax(Variable):
    value_type = float
    entity = Person
    label = "Oregon employee statewide transit tax"
    documentation = "Employee-side Oregon statewide transit tax withholding."
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.OR

    def formula_2018(person, period, parameters):
        july = period.first_month.offset(6, MONTH)
        p = parameters(july).gov.states["or"].tax.payroll.statewide_transit
        return p.employee_rate * person("or_statewide_transit_taxable_wages", period)

    def formula_2019(person, period, parameters):
        rate = person("or_employee_statewide_transit_tax_rate", period)
        return rate * person("or_statewide_transit_taxable_wages", period)
