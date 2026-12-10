from policyengine_us.model_api import *


class self_employment_tips_after_net_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Self-employment tips after the tipped business net-income limit"
    documentation = (
        "The Schedule 1-A line 5 amount before combining the filers' tips. "
        "The calculation assumes one tipped business per person. For "
        "multiple businesses, supply the sum of tips allowed after applying "
        "the net-income limit to each business separately."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s224/#c",
        "https://www.irs.gov/instructions/i1040gi",
    )

    def formula(person, period, parameters):
        business_tips = person("self_employment_tip_income", period)
        if not (business_tips > 0).any():
            return person.empty_array()

        business_deductions = add(
            person,
            period,
            [
                "self_employment_tax_ald_person",
                "self_employed_pension_contribution_ald_person",
                "self_employed_health_insurance_ald_person",
            ],
        )
        net_income = person("self_employment_income", period) - business_deductions
        return min_(max_(0, business_tips), max_(0, net_income))
