from policyengine_us.model_api import *


class md_itemized_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Maryland itemized deductions"
    unit = USD
    definition_period = YEAR
    reference = [
        "https://mgaleg.maryland.gov/2022RS/Statute_Web/gtg/10-218.pdf#page=1",
        "https://interactive.marylandtaxes.gov/Individuals/iFile_ChooseForm/PriorYearForms/Resident_Booklet_2021.pdf#page=5",
        "https://interactive.marylandtaxes.gov/Individuals/iFile_ChooseForm/PriorYearForms/Resident_Booklet_2022.pdf#page=5",
        "https://mgaleg.maryland.gov/2025RS/Chapters_noln/CH_604_hb0352e.pdf#page=167",  # Maryland House Bill 352 - Budget Reconciliation and Financing Act of 2025
        # Tax-General 10-218(b)(1) and (b)(3): federal itemized deductions,
        # less income taxes net of their pro rata share of the section 68
        # reduction.
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gtg&section=10-218&enactments=false",
        # Section 68 as amended by P.L. 119-21, sec. 70111, from 2026.
        # PDF pages 94-95
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=94",
    ]
    defined_for = StateCode.MD

    def formula(tax_unit, period, parameters):
        # Tax-General 10-218(b)(3) removes only income tax claimed on Schedule A.
        cap = tax_unit("salt_cap", period)
        capped_property_tax = tax_unit("capped_property_taxes", period)
        real_estate_tax = add(tax_unit, period, ["real_estate_taxes"])
        property_tax = real_estate_tax + tax_unit(
            "personal_property_tax_deduction", period
        )
        income_tax = add(
            tax_unit, period, ["state_withheld_income_tax", "local_income_tax"]
        )
        sales_tax = tax_unit("state_and_local_sales_tax", period)
        salt_with_income_tax = min_(cap, property_tax + income_tax)
        salt_with_sales_tax = min_(cap, property_tax + sales_tax)
        # Elect sales tax on a federal tie, including a tie at the cap.
        claims_sales_tax = salt_with_sales_tax >= salt_with_income_tax

        # A household can enter its deduction or its capped property tax as a
        # total. The total then differs from the taxes behind it, and nothing
        # shows which tax was claimed, so read the excess as income tax.
        federal_salt = max_(salt_with_income_tax, salt_with_sales_tax)
        if parameters(
            period
        ).gov.simulation.limit_itemized_deductions_to_taxable_income:
            agi = tax_unit("adjusted_gross_income", period)
            exemptions = tax_unit("exemptions", period)
            federal_salt = min_(federal_salt, max_(0, agi - exemptions))
        taxes_match_totals = np.isclose(
            tax_unit("salt_deduction", period), federal_salt, rtol=0, atol=0.05
        ) & np.isclose(
            capped_property_tax, min_(real_estate_tax, cap), rtol=0, atol=0.05
        )
        allowed_salt = where(
            claims_sales_tax & taxes_match_totals,
            salt_with_sales_tax,
            capped_property_tax,
        )
        base_itemized = tax_unit("itemized_deductions_less_salt", period) + allowed_salt
        if parameters(period).gov.irs.deductions.itemized.limitation.obbb.applies:
            # Tax-General 10-218(b)(1) starts from federal itemized deductions
            # after the section 68 reduction R, and 10-218(b)(3) subtracts
            # the income taxes I net of their pro rata share of R:
            # T - R - I + R * I / T, where T is the pre-reduction total.
            # With I = T - base this equals base * (1 - R / T).
            total = tax_unit("total_itemized_taxable_income_deductions", period)
            reduction = tax_unit("itemized_taxable_income_deductions_reduction", period)
            mask = total > 0
            reduction_share = np.zeros_like(total)
            reduction_share[mask] = reduction[mask] / total[mask]
            base_itemized = base_itemized * (1 - reduction_share)

        # Apply income-based phase-out if applicable
        p = parameters(period).gov.states.md.tax.income.deductions.itemized
        if p.phase_out.applies:
            filing_status = tax_unit("filing_status", period)
            md_agi = tax_unit("adjusted_gross_income", period)

            # Calculate phase-out reduction
            excess_income = max_(md_agi - p.phase_out.threshold[filing_status], 0)
            phase_out_reduction = excess_income * p.phase_out.rate

            # Apply phase-out (itemized deductions cannot go below zero)
            return max_(base_itemized - phase_out_reduction, 0)

        # When phase-out does not apply, no phase-out
        return base_itemized
