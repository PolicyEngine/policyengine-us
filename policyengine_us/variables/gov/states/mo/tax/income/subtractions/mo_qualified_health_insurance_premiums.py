from policyengine_us.model_api import *


class mo_qualified_health_insurance_premiums(Variable):
    value_type = float
    entity = Person
    label = "Missouri qualified health insurance premiums"
    unit = USD
    definition_period = YEAR
    reference = (
        # Subsection 7
        "https://revisor.mo.gov/main/OneSection.aspx?section=143.121",
        "https://dor.mo.gov/forms/5695.pdf",  # Lines 1-17
        # PDF pages 7, 15
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2025.pdf#page=7",
        "https://www.irs.gov/pub/irs-pdf/f1040sa.pdf",
        # Subsection (a)(1): Part B premiums are deducted from Social
        # Security benefits.
        "https://www.law.cornell.edu/uscode/text/42/1395s",
    )
    documentation = (
        "Health insurance premiums eligible for the Missouri subtraction, "
        "excluding premiums already deducted through the self-employed health "
        "insurance deduction or federal itemization. Premiums come from "
        "medical_expense_health_insurance_premiums: a nonzero direct "
        "health_insurance_premiums input, taken to include any Medicare Part "
        "B premium, or else non-Medicare premiums plus the modeled Part B "
        "premium. Form 5695 lines 1-5 count premiums withheld from Social "
        "Security benefits at the filers' taxable share of those benefits "
        "(federal Form 1040 line 6b over line 6a). The model treats a Part B "
        "premium, up to the person's Social Security benefits, as withheld, "
        "and counts other premiums in full (line 6). Premiums taken as the "
        "federal self-employed health insurance deduction come out of the "
        "other premiums first. The filers' Social Security lines leave out "
        "dependents' benefits, which belong on the dependents' own returns, "
        "so dependents' withheld premiums are excluded. Not modeled: Part D "
        "and Medicare Advantage premiums withheld from benefits, and Part B "
        "premiums withheld from railroad retirement annuities. "
        "Premium inputs follow "
        "payer attribution: record a person's premiums on the person who paid "
        "them, including all parent-paid family coverage on the parent. "
        "Form 5695 pools the premiums of the taxpayer and spouse. Each "
        "filer's SE deduction exclusion is capped at their own premiums, and "
        "their deductions are limited to the actual tax-unit federal deduction. "
        "A supplied tax-unit SE deduction without corresponding person "
        "deductions is allocated across the filers' remaining premiums. "
        "Form 5695's federal medical deduction ratio is rounded to a whole "
        "percent; half-percent ties round up, consistent with Missouri's "
        "percentage-rounding examples."
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        tax_unit = person.tax_unit
        # RSMo 143.121.7(1) counts what the taxpayer paid. Form 5695 lines 4-8
        # pool the payments of the taxpayer and spouse.
        filer = not_(person("is_tax_unit_dependent", period))
        person_premiums = (
            max_(person("medical_expense_health_insurance_premiums", period), 0) * filer
        )
        person_se_ald = (
            max_(person("self_employed_health_insurance_ald_person", period), 0)
            * filer
        )
        tax_unit_se_ald = max_(
            tax_unit("self_employed_health_insurance_ald", period), 0
        )
        filers_person_se_ald = tax_unit.sum(person_se_ald)
        # A supplied unit deduction can be smaller than the modeled personal
        # deductions. Respect the actual amount claimed on the filers' return.
        filer_scale = np.divide(
            min_(tax_unit_se_ald, filers_person_se_ald),
            filers_person_se_ald,
            out=np.zeros_like(filers_person_se_ald),
            where=filers_person_se_ald > 0,
        )
        attributed_se_ald = person_se_ald * filer_scale
        # MO-1040 instructions, page 15, exclude federally deducted premiums
        # from Form 5695's pool before applying its Schedule A overlap ratio.
        person_eligible_premiums = max_(person_premiums - attributed_se_ald, 0)
        # Reconcile a directly supplied tax-unit ALD. Compare against actual
        # person ALDs, so an unmatched payer's deduction cannot consume another
        # person's premiums merely because its own exclusion was capped.
        unattributed_ald = max_(tax_unit_se_ald - filers_person_se_ald, 0)
        tax_unit_filer_premiums = tax_unit.sum(person_eligible_premiums)
        unattributed_share = np.divide(
            person_eligible_premiums,
            tax_unit_filer_premiums,
            out=np.zeros_like(person_eligible_premiums),
            where=tax_unit_filer_premiums > 0,
        )
        person_eligible_premiums -= unattributed_share * min_(
            unattributed_ald, tax_unit_filer_premiums
        )

        # Form 5695 lines 1-5 count premiums withheld from Social Security
        # benefits only at the taxable share of the benefits, the part that
        # federal taxable income includes (RSMo 143.121.7). Part B premiums
        # are deducted from Social Security benefits (42 U.S.C. 1395s(a)(1)),
        # and a deduction cannot exceed the benefits.
        social_security = max_(person("social_security", period), 0)
        part_b_premium = max_(person("medicare_part_b_premium", period), 0)
        withheld_premiums = min_(part_b_premium, social_security)
        # Premiums taken as the federal self-employed health insurance
        # deduction leave the other premiums (line 6) first, so line 4 is the
        # remaining pool up to the withheld amount.
        eligible_withheld_premiums = min_(withheld_premiums, person_eligible_premiums)
        other_premiums = person_eligible_premiums - eligible_withheld_premiums
        # Line 3 divides federal Form 1040 line 6b by line 6a. Those lines
        # hold only the filers' benefits. A dependent's benefits go on the
        # dependent's own return, so a dependent's withheld premiums count
        # for nothing here.
        filers_social_security = tax_unit(
            "tax_unit_social_security_for_taxability", period
        )
        taxable_social_security = tax_unit("tax_unit_taxable_social_security", period)
        taxable_share = np.divide(
            taxable_social_security,
            filers_social_security,
            out=np.zeros_like(filers_social_security),
            where=filers_social_security > 0,
        )
        # Line 7 adds line 5 (line 4 times line 3) and line 6.
        qualifying_premiums = (
            eligible_withheld_premiums * where(filer, taxable_share, 0) + other_premiums
        )
        tax_unit_premiums = tax_unit.sum(qualifying_premiums)

        # Form 5695 lines 10-12 use Schedule A lines 1 and 4, with the ratio
        # rounded to a full percent. Half-up ties follow the percentage example
        # in the MO-1040 instructions, page 7 (97.5% becomes 98%).
        medical_expenses = tax_unit("itemized_medical_expenses", period)
        medical_deduction = tax_unit("medical_expense_deduction", period)
        # Divide in float64 before rounding so float32 error cannot turn an
        # exact half-percent tie, such as 5,850 / 10,000, into a value below it.
        medical_percent = np.divide(
            medical_deduction.astype(np.float64) * 100,
            medical_expenses,
            out=np.zeros_like(medical_expenses, dtype=np.float64),
            dtype=np.float64,
            where=medical_expenses > 0,
        )
        rounded_ratio = np.floor(medical_percent + 0.5) / 100
        remaining_premiums = max_(tax_unit_premiums * (1 - rounded_ratio), 0)

        # Lines 16-17 cap the unit's subtraction at federal taxable income,
        # then allocate it by each filer's share of the qualifying premiums.
        person_share = np.divide(
            qualifying_premiums,
            tax_unit_premiums,
            out=np.zeros_like(qualifying_premiums),
            where=tax_unit_premiums > 0,
        )
        itemizes = tax_unit("tax_unit_itemizes", period)
        taxable_income = tax_unit("taxable_income", period)
        return person_share * min_(
            where(itemizes, remaining_premiums, tax_unit_premiums), taxable_income
        )
