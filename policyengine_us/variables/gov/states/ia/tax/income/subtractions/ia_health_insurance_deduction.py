from policyengine_us.model_api import *


class ia_health_insurance_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa health insurance deduction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Iowa subtraction for post-tax health insurance premiums, including "
        "Medicare and long-term care premiums, paid by a head or spouse aged "
        "65 or older, for tax units whose income for this test is below the "
        "limit. Premiums deducted through the federal self-employed health "
        "insurance deduction are excluded, and an itemizer excludes the "
        "share of Schedule A premiums allowed as a medical expense deduction. "
        "Premium inputs follow payer attribution, and long-term care premiums "
        "sit on the insured person, who the model treats as the payer."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/code/422.7.pdf#page=6",
        "https://revenue.iowa.gov/media/2811/download?inline#page=71",
        # PDF pages 68-69
        "https://revenue.iowa.gov/media/4152/download?inline#page=68",
        # PDF pages 72-74
        "https://revenue.iowa.gov/media/4435/download?inline#page=72",
    )
    defined_for = "ia_income_tax_base_applies"

    def formula_2023(tax_unit, period, parameters):
        p = parameters(period).gov.states.ia.tax.income.subtractions.health_insurance
        person = tax_unit.members
        filer = not_(person("is_tax_unit_dependent", period))
        eligible_payer = filer & (person("age", period) >= p.age_threshold)
        # Premiums that enter federal Schedule A, line 1: health insurance
        # premiums and long-term care premiums up to the federal age limit,
        # less the self-employed health insurance deduction.
        health_premiums = person("medical_expense_health_insurance_premiums", period)
        long_term_care_premiums = person("long_term_health_insurance_premiums", period)
        federal_long_term_care_premiums = person(
            "eligible_long_term_care_premiums", period
        )
        self_employed_deduction = max_(
            0, person("self_employed_health_insurance_ald_person", period)
        )
        schedule_a_premiums = max_(
            0,
            health_premiums + federal_long_term_care_premiums - self_employed_deduction,
        )
        # Long-term care premiums above the federal limit are deductible in
        # Iowa regardless of age.
        excess_long_term_care_premiums = max_(
            0, long_term_care_premiums - federal_long_term_care_premiums
        )
        # An itemizer deducts the part of the Schedule A premiums that the
        # medical expense floor disallowed, in proportion to total medical
        # expenses (Schedule A lines 1 and 4). Iowa Code 422.7(18)(a) allows
        # premiums "to the extent not otherwise deducted in computing federal
        # taxable income", so this applies from 2023.
        medical_expenses = tax_unit("itemized_medical_expenses", period)
        medical_deduction = tax_unit("medical_expense_deduction", period)
        deducted_share = np.divide(
            medical_deduction,
            medical_expenses,
            out=np.zeros_like(medical_expenses),
            where=medical_expenses > 0,
        )
        itemizes = tax_unit("tax_unit_itemizes", period)
        undeducted_share = where(itemizes, 1 - min_(deducted_share, 1), 1)
        eligible_schedule_a_premiums = tax_unit.sum(
            schedule_a_premiums * eligible_payer
        )
        eligible_excess_premiums = tax_unit.sum(
            excess_long_term_care_premiums * eligible_payer
        )
        deduction = (
            eligible_schedule_a_premiums * undeducted_share + eligible_excess_premiums
        )
        income = tax_unit("ia_health_insurance_deduction_income", period)
        return where(income < p.income_limit, deduction, 0)
