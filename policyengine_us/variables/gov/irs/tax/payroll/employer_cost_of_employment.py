from policyengine_us.model_api import *


class employer_cost_of_employment(Variable):
    value_type = float
    entity = Person
    label = "Employer cost of employment"
    documentation = (
        "Gross payroll-tax wages plus employer-side payroll taxes, less "
        "md_famli_employer_pickup. Both of the first two include that Maryland "
        "FAMLI contribution, so subtracting it counts it once. Does not "
        "include benefits such as health insurance. Payroll-tax wages leave "
        "out pre-tax contributions and any tips or overtime a reform exempts, "
        "so this is not the cost that "
        "employer_payroll_tax_fixed_employer_cost_change holds fixed, which "
        "is all pay plus the Maryland contribution and federal employer taxes."
    )
    definition_period = YEAR
    unit = USD

    def formula(person, period, parameters):
        # Maryland FAMLI pickup is already part of payroll-tax wages.
        return (
            person("payroll_tax_gross_wages", period)
            + person("employer_payroll_tax", period)
            - person("md_famli_employer_pickup", period)
        )
