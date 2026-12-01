from policyengine_us.model_api import *


class taxsim_tfica(Variable):
    value_type = float
    entity = TaxUnit
    label = "Employee share of FICA + SECA + Additional Medicare Tax"
    unit = USD
    definition_period = YEAR

    def formula(tax_unit, period, parameters):
        seca = add(tax_unit, period, ["self_employment_tax"])
        if parameters(period).gov.contrib.ubi_center.flat_tax.abolish_payroll_tax:
            return seca
        return seca + add(
            tax_unit,
            period,
            [
                "employee_social_security_tax",
                "employee_medicare_tax",
                "additional_medicare_tax",
            ],
        )
