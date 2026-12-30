from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.itemized_taxable_income_deductions import (
    itemized_amounts,
)
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.itemized_taxable_income_deductions_reduction import (
    itemized_input_mask,
    section_68_reduction_given_itemized_deductions,
)


class id_itemized_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Idaho itemized deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_03-01-2023.pdf#page=8",
        "https://tax.idaho.gov/wp-content/uploads/forms/EFO00089/EFO00089_09-23-2021.pdf#page=1",
        "https://legislature.idaho.gov/statutesrules/idstat/Title63/T63CH30/SECT63-3022/",  # Idaho Code 63-3022 (subtractions/itemized framework)
        "https://tax.idaho.gov/wp-content/uploads/forms/EFO00088/EFO00088_03-02-2026.pdf#page=13",  # Idaho Form 39R - Additions and Subtractions instructions (foreign-tax addback rule)
        # PDF pages 94-95 (P.L. 119-21, sec. 70111, IRC 68 from 2026).
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=94",
    )
    defined_for = StateCode.ID

    def formula(tax_unit, period, parameters):
        # Supplied Schedule A totals already represent the claimant's
        # actual deductions, even if component expenses are incomplete.
        # Check their provenance before calculating either aggregate.
        itemized = "itemized_taxable_income_deductions"
        entered_final = itemized_input_mask(tax_unit, period, itemized)
        entered_total = itemized_input_mask(
            tax_unit, period, "total_itemized_taxable_income_deductions"
        )
        # Idaho reduces the federal itemized deductions by the SALT deduction.
        # When foreign tax is claimed as a federal itemized deduction, it is
        # already in itemized_taxable_income_deductions; when claimed as a
        # federal credit (Form 1116), it is not in itemized deductions and
        # there is nothing to add back. Idaho Form 39R instructions
        # ("Do not include foreign taxes as a subtraction, since they're
        # claimed as part of the Idaho itemized deduction, if allowable")
        # are consistent with no unconditional addback here. The contrary
        # Form 40 line 14 instruction is recorded in source_conflicts.
        id_salt_ded = tax_unit("id_salt_deduction", period)
        itemized_ded = tax_unit(itemized, period)
        if entered_final.all():
            return max_(0, itemized_ded - id_salt_ded)
        federal_medical = tax_unit("medical_expense_deduction", period)
        claimant_medical = tax_unit(
            "id_health_insurance_premiums_medical_deduction", period
        )
        medical_adjustment = where(
            entered_final | entered_total, 0, federal_medical - claimant_medical
        )

        # In a derived total, an explicit Idaho medical deduction can replace
        # the Schedule A amount used by default.
        p = parameters(period).gov.irs.deductions.itemized.limitation
        if p.applies and p.obbb.applies:
            total, reduction = itemized_amounts(tax_unit, period, parameters)
            # Carry cents past federal storage only for the ordinary deduction.
            # A different reform result (including repeal) stands as computed.
            ordinary = max_(0, total - reduction).astype(itemized_ded.dtype)
            derived = ~entered_final & (
                (itemized_ded == ordinary) | entered_final.any()
            )
            corrected = max_(0, total.astype(np.float64) - medical_adjustment)
            if (medical_adjustment != 0).any():
                # Only the statutory reduction changes with the medical base.
                statutory = section_68_reduction_given_itemized_deductions(
                    tax_unit, period, parameters, total
                )
                entered = itemized_input_mask(
                    tax_unit, period, "itemized_taxable_income_deductions_reduction"
                )
                reduction = where(
                    ~entered & (reduction == statutory) & (reduction > 0),
                    section_68_reduction_given_itemized_deductions(
                        tax_unit, period, parameters, corrected
                    ),
                    reduction,
                )
            return max_(
                0, where(derived, corrected - reduction, itemized_ded) - id_salt_ded
            )
        # The legacy Pease ceiling excludes medical deductions, so its
        # reduction does not change when this medical component is corrected.
        return max_(
            0,
            itemized_ded - medical_adjustment - id_salt_ded,
        )
