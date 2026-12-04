from policyengine_us.model_api import *


class dc_employer_paid_leave_tax_rate(Variable):
    value_type = float
    entity = Person
    label = "District of Columbia employer paid leave tax rate"
    documentation = (
        "Annual effective rate of the District of Columbia Paid Family Leave "
        "tax. The annual rate averages the rates in force in each month of "
        "the period, assuming wages are paid evenly over the year."
    )
    definition_period = YEAR
    unit = "/1"
    defined_for = StateCode.DC
    reference = (
        "https://dcpaidfamilyleave.dc.gov/employer-information/",
        # PDF pages 6-7
        "https://does.dc.gov/sites/default/files/dc/sites/does/publication/attachments/Employment%20Services%20Department%20of%20%207%20DCMR%20%20Ch.%2034%20%20Paid%20Leave%20Contributions.pdf#page=6",
    )

    def formula(person, period, parameters):
        months = period.get_subperiods(MONTH)
        return sum(
            parameters(month).gov.states.dc.tax.payroll.paid_leave.employer_rate
            for month in months
        ) / len(months)
