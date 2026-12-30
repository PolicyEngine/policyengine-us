from policyengine_us.model_api import *


class employer_cost_of_employment(Variable):
    value_type = float
    entity = Person
    label = "Employer cost of employment"
    documentation = (
        "Gross payroll-tax wages plus employer-side payroll taxes, less "
        "Colorado and Maryland FAMLI pickups included in both amounts. "
        "Subtracting these counts each pickup once. Does not "
        "include benefits such as health insurance. Payroll-tax wages leave "
        "out pre-tax contributions and any tips or overtime a reform exempts, "
        "so this is not the cost that "
        "employer_payroll_tax_fixed_employer_cost_change holds fixed, which "
        "is all pay plus the Maryland contribution and federal employer taxes."
    )
    definition_period = YEAR
    unit = USD

    def formula(person, period, parameters):
        pickup = person("md_famli_employer_pickup", period)
        # The Colorado pickup first enters payroll-tax wages in 2026.
        if period.start.year >= 2026:
            pickup = pickup + person("co_famli_employer_pickup", period)
        return (
            person("payroll_tax_gross_wages", period)
            + person("employer_payroll_tax", period)
            - pickup
        )
