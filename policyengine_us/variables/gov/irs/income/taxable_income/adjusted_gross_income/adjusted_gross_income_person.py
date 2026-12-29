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
        "deductions are on their own return, so their calculated amount here "
        "is zero. A dependent claiming Illinois Benefit Access independently "
        "can enter their own complete federal AGI, including taxable Social "
        "Security and equivalent Tier I benefits (26 USC 86). Report the "
        "equivalent portion separately in il_bap_railroad_social_security_equivalent "
        "when the taxable amount is unknown. For 2020, the estimate restores "
        "unemployment excluded under 26 USC 85(c) only for combined income, "
        "assuming Illinois retains the exclusion under 320 ILCS 25/3.07."
    )
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s62/"

    def formula(person, period, parameters):
        gross_income = person("irs_gross_income", period)
        # A tax unit dependent's deductions are on their own return, as
        # irs_gross_income leaves their income off this one.
        not_dependent = ~person("is_tax_unit_dependent", period)
        deductions = person("above_the_line_deductions_person", period)
        agi = gross_income - not_dependent * deductions
        if parameters(period).gov.contrib.ubi_center.basic_income.taxable:
            agi += not_dependent * person("basic_income_person", period)
        return agi
