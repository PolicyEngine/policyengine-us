from policyengine_us.model_api import *


class mt_interest_exemption_indiv(Variable):
    value_type = float
    entity = Person
    label = "Montana interest exemption for separate filing"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2022_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=25",
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2023_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=24",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        # On a separate return, only a filer aged 65+ qualifies, and only for
        # their own taxable interest up to the separate-filing cap ($800).
        p = parameters(period).gov.states.mt.tax.income.exemptions
        if p.applies:
            head_or_spouse = person("is_tax_unit_head_or_spouse", period)
            eligible = head_or_spouse & (
                person("age", period) >= p.interest.age_threshold
            )
            interest = max_(person("taxable_interest_income", period), 0)
            return where(eligible, min_(p.interest.cap.SEPARATE, interest), 0)
        return 0
