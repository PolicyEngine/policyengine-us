from policyengine_us.model_api import *
from policyengine_us.variables.input.employer_payroll import payroll_value


class or_employee_statewide_transit_tax_rate(Variable):
    value_type = float
    entity = Person
    label = "Oregon employee statewide transit tax rate"
    documentation = (
        "Annual effective rate of the Oregon statewide transit tax. Employers "
        "began withholding the tax on July 1, 2018. The annual rate averages "
        "the rates in effect at the start of each month, assuming wages "
        "accrue evenly over the year."
    )
    definition_period = YEAR
    unit = "/1"
    defined_for = StateCode.OR
    reference = (
        "https://www.oregonlegislature.gov/bills_laws/ors/ors320.html",
        "https://www.oregon.gov/dor/programs/businesses/pages/statewide-transit-tax.aspx",
    )

    def formula(person, period, parameters):
        months = period.get_subperiods(MONTH)
        estimate = sum(
            parameters(month)
            .gov.states["or"]
            .tax.payroll.statewide_transit.employee_rate
            for month in months
        ) / len(months)
        return payroll_value(
            person, period, "or_employee_statewide_transit_tax_rate", estimate
        )
