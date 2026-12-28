from policyengine_us.model_api import *


class itemized_medical_expenses_is_schedule_a(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Supplied itemized medical expenses are the Schedule A subtotal"
    definition_period = YEAR
    reference = (
        "https://www.irs.gov/pub/irs-prior/i1040sca--2025.pdf#page=2",
        "https://ndlegis.gov/cencode/t57c02.pdf#page=16",
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2025/1040i.pdf#page=25",
        # PDF pages 32-33
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2022_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=32",
    )
    documentation = (
        "Set to true when supplying Schedule A line 1 as "
        "itemized_medical_expenses instead of gross paid medical expenses. "
        "North Dakota's renter refund uses this to restore medical expenses "
        "the applicant's dependents paid and Schedule A leaves out. New "
        "Jersey's medical expense deduction uses it to avoid subtracting "
        "dependent-paid premiums a second time, and Montana's 2017–2023 "
        "joint deduction uses it to remove only the premiums inside the "
        "subtotal. "
        "Report any self-employed premium exclusion separately in "
        "itemized_medical_expenses_applied_exclusion."
    )
