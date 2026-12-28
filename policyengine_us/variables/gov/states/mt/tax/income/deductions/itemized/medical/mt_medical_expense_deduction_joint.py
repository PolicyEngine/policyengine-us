from policyengine_us.model_api import *


class mt_medical_expense_deduction_joint(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Montana medical expense deduction when married couples are filing jointly"
    reference = (
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2/2022_Montana_Individual_Income_Tax_Return_Form_2.pdf#page=7",
        # PDF pages 32-33
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2022_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=32",
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2024_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=15",
        # MCA 2021 § 15-30-2131(1)(a) and (1)(g)
        "https://mca.legmt.gov/bills/2022/mca/title_0150/chapter_0300/part_0210/section_0310/0150-0300-0210-0310.html",
    )
    unit = USD
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.tax.income.deductions.itemized
        if p.state_specific_deduction_applies:
            tax_unit = person.tax_unit
            floor = parameters(period).gov.irs.deductions.itemized.medical.floor
            # Lines 2 and 3 account for premiums separately. Take only the
            # medical and long-term care premiums still in the subtotal out
            # of the line 1 base.
            filer_premiums = tax_unit_non_dep_sum(
                "medical_expense_health_insurance_premiums", tax_unit, period
            )
            simulation = tax_unit.simulation
            supplied_subtotal = has_input_for_period(
                simulation, "itemized_medical_expenses", period
            )
            supplied_exclusion = has_input_for_period(
                simulation, "itemized_medical_expenses_applied_exclusion", period
            )
            dependent_premiums_in_subtotal = 0
            dependent_exclusion_in_subtotal = 0
            if supplied_subtotal:
                # A legacy subtotal includes dependent premiums. The part
                # of its applied exclusion above the filers' own exclusion
                # can also include premiums a dependent already deducted.
                # Either marker identifies a subtotal that omits those
                # premiums, so do not take them out of line 1 again.
                schedule_a = tax_unit("itemized_medical_expenses_is_schedule_a", period)
                filer_only = (
                    tax_unit("itemized_medical_expenses_filer_only", period)
                    | schedule_a
                )
                all_premiums = add(
                    tax_unit, period, ["medical_expense_health_insurance_premiums"]
                )
                filer_exclusion = add(
                    tax_unit,
                    period,
                    [
                        "itemized_medical_expenses_excluded_premiums",
                        "itemized_medical_expenses_excluded_long_term_care_premiums",
                    ],
                )
                dependent_exclusion = min_(
                    tax_unit(
                        "itemized_medical_expenses_excluded_dependent_premiums", period
                    ),
                    max_(
                        0,
                        tax_unit("itemized_medical_expenses_applied_exclusion", period)
                        - filer_exclusion,
                    ),
                )
                dependent_exclusion_in_subtotal = where(
                    filer_only, 0, dependent_exclusion
                )
                dependent_premiums_in_subtotal = (
                    where(filer_only, 0, all_premiums - filer_premiums)
                    - dependent_exclusion_in_subtotal
                )

            if supplied_subtotal or supplied_exclusion:
                applied_exclusion = max_(
                    0, tax_unit("itemized_medical_expenses_applied_exclusion", period)
                )
                medical_exclusion = min_(
                    filer_premiums, applied_exclusion - dependent_exclusion_in_subtotal
                )
            else:
                medical_exclusion = tax_unit(
                    "itemized_medical_expenses_excluded_premiums", period
                )
            premiums_in_subtotal = (
                filer_premiums - medical_exclusion + dependent_premiums_in_subtotal
            )
            expense = max_(
                0,
                tax_unit("itemized_medical_expenses", period)
                - premiums_in_subtotal
                - tax_unit("itemized_medical_expenses_long_term_care_premiums", period),
            )
            # Line 1b takes Montana AGI from page 1, line 14. A joint return
            # reports that line in a single column, so the floor applies to
            # the return's pooled Montana AGI.
            montana_agi = tax_unit("mt_agi_joint", period)
            floored_expense = max_(0, expense - floor * montana_agi)
            # Lines 2 and 3: medical and long-term care insurance premiums not
            # deducted elsewhere, in full.
            deduction = floored_expense + tax_unit("mt_premium_deduction_joint", period)
        else:
            # From 2024, Form 2 line 2 takes federal itemized deductions
            # (Worksheet A), so the federal floor on federal AGI applies.
            deduction = person.tax_unit("medical_expense_deduction", period)
        is_head = person("is_tax_unit_head", period)
        return is_head * deduction
