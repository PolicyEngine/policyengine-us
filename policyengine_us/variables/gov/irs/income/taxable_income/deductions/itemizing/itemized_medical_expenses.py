from policyengine_us.model_api import *


class itemized_medical_expenses(Variable):
    value_type = float
    entity = TaxUnit
    label = "Itemized medical expenses"
    unit = USD
    definition_period = YEAR
    reference = [
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partVII-sec213.htm",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partVI-sec162.htm",
        "https://www.ecfr.gov/current/title-26/section-1.213-1#p-1.213-1(a)(1)",
        # PDF pages 1-2.
        "https://www.irs.gov/pub/irs-prior/i1040sca--2025.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/i1040sca--2022.pdf#page=2",
        # CPS ASEC wording of the premium and medical care questions, PDF
        # pages 2-3.
        "https://www.census.gov/content/dam/Census/library/working-papers/2015/demo/Medical-Out-of-pocket-Expenses-CPSASEC-2013-2014.pdf#page=2",
    ]
    documentation = (
        "Medical expenses counted before applying the itemized medical "
        "expense deduction floor. IRC Section 213(d)(1) defines medical care "
        "to include amounts paid for diagnosis, cure, mitigation, treatment, "
        "or prevention of disease; transportation primarily for essential "
        "medical care; qualified long-term care services; and insurance "
        "premiums covering medical care, with long-term care insurance premiums "
        "counted up to the section 213(d)(10) limit for the insured person's "
        "age. Health insurance premium inputs record who paid, including the "
        "full cost of family coverage regardless of who is covered. Only the "
        "head's and spouse's health insurance premiums count, including "
        "coverage they bought for dependents. Section 162(l)(3) excludes the "
        "filers' deducted premiums up to their premium pool. Long-term care "
        "premiums are recorded on the insured person and included net of "
        "deducted premiums. Other medical expenses are recorded on the "
        "person cared for. The estimate treats that amount as filer-paid "
        "except for the portion reported in "
        "tax_unit_dependent_paid_other_medical_expenses. A supplied value "
        "bypasses this formula and is used as given. By default it is taken as "
        "medical costs paid before any self-employed exclusion "
        "(itemized_medical_expenses_applied_exclusion is 0). If it is a Schedule "
        "A line 1 amount that already leaves out premiums taken as the "
        "self-employed health insurance deduction, also supply all of those "
        "premiums, medical and long-term care, as "
        "itemized_medical_expenses_applied_exclusion; the exclusion is taken "
        "from the head's and spouse's medical insurance premiums first, as this "
        "formula does. Report any long-term care premiums still inside the "
        "supplied value, by that same split, in "
        "itemized_medical_expenses_long_term_care_premiums. Federal Schedule A "
        "and New Mexico use the supplied subtotal as given; New Mexico's "
        "medical care expense deduction then takes off what a federal "
        "itemizer deducted. At an adjusted gross income of zero or less, that "
        "deduction caps care at the filers' own other_medical_expenses unless "
        "dependent payments are reported, including an explicit zero. Then "
        "the cap includes eligible care the filers paid for dependents. New Mexico's "
        "senior credit also restores the supplied exclusion, and so does its "
        "senior exemption unless the filers report "
        "nm_qualifying_medical_expenses_paid for the year; complete reports "
        "decide the exemption instead, one amount for each filer aged 65 or "
        "older whose own payments exceed the threshold. North Dakota, "
        "New Jersey and Montana's 2017–2023 joint deduction instead retain "
        "the legacy state adjustments by default, treating a supplied "
        "subtotal as including dependent-paid health premiums. Set "
        "itemized_medical_expenses_filer_only when the supplied subtotal "
        "excludes dependent-paid health premiums. All three state "
        "adjustments also recognize itemized_medical_expenses_is_schedule_a "
        "for a supplied Schedule A subtotal. These flags do not change "
        "the supplied federal value."
    )

    def formula(tax_unit, period, parameters):
        # IRC 213(a) counts what the head and spouse paid. Premium inputs sit
        # on the payer, so take only their premiums, which include coverage
        # they bought for dependents; a dependent's own payments are not the
        # filers' expenses.
        premiums = tax_unit_non_dep_sum(
            "medical_expense_health_insurance_premiums", tax_unit, period
        )
        # The federal ALD covers the head and spouse; dependents take their
        # own SE deductions on their own returns. Bound the exclusion to the
        # corresponding filer premiums, leaving other medical costs intact.
        excluded_premiums = tax_unit(
            "itemized_medical_expenses_excluded_premiums", period
        )
        # Eligible long-term care premiums less the part the same deduction
        # took.
        long_term_care_premiums = tax_unit(
            "itemized_medical_expenses_long_term_care_premiums", period
        )
        # Patient totals include bills paid by other household members.
        # Remove payments identified as coming from tax-unit dependents.
        other_expenses = add(tax_unit, period, ["other_medical_expenses"])
        dependent_paid_expenses = tax_unit(
            "tax_unit_dependent_paid_other_medical_expenses", period
        )
        # Without recorded bills there is nothing to take off.
        filer_paid_other_expenses = max_(other_expenses - dependent_paid_expenses, 0)
        return (
            premiums
            - excluded_premiums
            + long_term_care_premiums
            + filer_paid_other_expenses
        )
