from policyengine_us.model_api import *


class adjusted_gross_income_person(Variable):
    value_type = float
    entity = Person
    label = "Federal adjusted gross income for each person"
    unit = USD
    documentation = (
        "Each person's part of the tax unit's federal AGI: their own gross "
        "income less their own above-the-line deductions "
        "(above_the_line_deductions_person). On a joint return a deduction "
        "that belongs to one spouse, such as their IRA deduction, lowers only "
        "that spouse's AGI. The head's and spouse's amounts add up to the tax "
        "unit's adjusted_gross_income. A tax unit dependent's income and "
        "deductions are on their own return, so their amount here is zero."
    )
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s62/"

    def formula(person, period, parameters):
        gross_income = person("irs_gross_income", period)
        # Apply the same return membership as irs_gross_income.
        on_return = ~person("is_tax_unit_dependent", period) & (
            person("is_related_to_head_or_spouse", period)
            | person("is_tax_unit_head_or_spouse", period)
        )
        deductions = person("above_the_line_deductions_person", period)
        agi = gross_income - on_return * deductions
        if parameters(period).gov.contrib.ubi_center.basic_income.taxable:
            agi += on_return * person("basic_income_person", period)
        return agi
