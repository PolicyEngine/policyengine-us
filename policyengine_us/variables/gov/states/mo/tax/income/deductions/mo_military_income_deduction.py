from policyengine_us.model_api import *


class mo_military_income_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Missouri military income deduction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Form MO-1040 Lines 18 and 19: military pay of the head and spouse "
        "that is in federal adjusted gross income. Line 18 covers active duty "
        "pay (RSMo 143.174) and Line 19 National Guard training and reserve "
        "pay (RSMo 143.175). From 2024 both deduct 100%, so the model deducts "
        "all of military_service_income, limited to each person's wages in "
        "federal AGI; enter the pay in employment_income as well. Before 2024 "
        "Line 19 deducted only part of reserve and Guard pay, and the input "
        "does not separate it from active duty pay, so the model applies the "
        "deduction from 2024. Pay for State Active Duty does not qualify and "
        "belongs outside military_service_income."
    )
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=143.174",
        "https://revisor.mo.gov/main/OneSection.aspx?section=143.175",
        # PDF pages 8-9, Lines 18 and 19.
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2026.pdf#page=8",
    )
    defined_for = StateCode.MO

    def formula_2024(tax_unit, period, parameters):
        person = tax_unit.members
        military_pay = max_(0, person("military_service_income", period))
        # Both sections reach pay only to the extent it is in federal AGI.
        wages_in_agi = max_(0, person("irs_employment_income", period))
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        return tax_unit.sum(min_(military_pay, wages_in_agi) * head_or_spouse)
