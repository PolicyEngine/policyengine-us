from policyengine_us.model_api import *


class employer_total_cost_of_employment(Variable):
    value_type = float
    entity = Person
    label = "Employer total cost of employment"
    documentation = (
        "Aggregate payroll-tax wages plus employer-level payroll taxes from "
        "employer input data, less employer_total_md_famli_employer_pickup. "
        "Both of the first two include the Maryland FAMLI employee "
        "contributions the employer pays, so subtracting them counts them once."
    )
    definition_period = YEAR
    unit = USD

    def formula(person, period, parameters):
        # Maryland FAMLI pickup is already part of payroll-tax wages.
        return (
            person("employer_total_payroll_tax_gross_wages", period)
            + person("employer_total_payroll_tax", period)
            - person("employer_total_md_famli_employer_pickup", period)
        )
