from policyengine_us.model_api import *


class irs_employment_income(Variable):
    value_type = float
    entity = Person
    label = "IRS employment income"
    unit = USD
    documentation = (
        "Employment income less payroll deductions, plus Colorado and "
        "Maryland FAMLI employee contributions paid by the employer."
    )
    definition_period = YEAR

    def formula(person, period, parameters):
        employment_income = person("employment_income", period)
        pre_tax_contributions = person("pre_tax_contributions", period)
        pickup = person("md_famli_employer_pickup", period) + person(
            "co_famli_employer_pickup", period
        )
        return max_(0, employment_income - pre_tax_contributions) + pickup
