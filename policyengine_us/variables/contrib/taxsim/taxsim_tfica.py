from policyengine_us.model_api import *


class taxsim_tfica(Variable):
    value_type = float
    entity = TaxUnit
    label = "Employee share of FICA + SECA + Additional Medicare Tax"
    unit = USD
    definition_period = YEAR
    reference = "https://taxsim.nber.org/taxsim35/"

    def formula(tax_unit, period, parameters):
        self_employment = tax_unit("self_employment_tax", period)
        if parameters(period).gov.contrib.ubi_center.flat_tax.abolish_payroll_tax:
            return self_employment
        return (
            add(
                tax_unit,
                period,
                [
                    "employee_social_security_tax",
                    "employee_medicare_tax",
                    "additional_medicare_tax",
                ],
            )
            + self_employment
        )
