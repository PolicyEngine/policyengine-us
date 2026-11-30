from policyengine_us.model_api import *


class pa_property_tax_or_rent_rebate_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Pennsylvania Property Tax/Rent Rebate income"
    unit = USD
    definition_period = YEAR
    reference = (
        # PDF pages 3, 7-9
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "2025_pa-1000_inst.pdf#page=3",
        # PA-1000 booklet, line 11b: net gambling and lottery winnings
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "dfo-03.pdf#page=40",
    )
    defined_for = StateCode.PA

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.pa.tax.property.property_tax_or_rent_rebate
        person = tax_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        adjusted_gross_income = tax_unit("adjusted_gross_income", period)
        above_the_line_deductions = tax_unit("above_the_line_deductions", period)
        taxable_social_security = tax_unit("tax_unit_taxable_social_security", period)
        half_counted_benefits = tax_unit.sum(
            head_or_spouse
            * add(
                person,
                period,
                [
                    "social_security",
                    "ssi",
                    # pa_ssp includes the Supplement for Personal Needs for
                    # Medicaid facility residents; the PA-1000 does not say
                    # whether the Department of Revenue treats it as SSP.
                    "pa_ssp",
                    "railroad_benefits",
                ],
            )
        )
        tax_exempt_income = tax_unit.sum(
            head_or_spouse
            * add(
                person,
                period,
                [
                    "tax_exempt_interest_income",
                    "tax_exempt_pension_income",
                    "tax_exempt_retirement_distributions",
                ],
            )
        )
        pa_1000_line_11_income = tax_unit.sum(
            head_or_spouse
            * add(
                person,
                period,
                [
                    "alimony_income",
                    "workers_compensation",
                    # The taxable part is already in adjusted_gross_income.
                    "tax_exempt_disability_benefits",
                ],
            )
        )
        # Line 11b counts net gambling and lottery winnings: losses offset the
        # winnings but may not exceed them. The winnings are already in
        # federal adjusted gross income.
        gambling_loss_offset = tax_unit.sum(
            head_or_spouse * person("pa_gambling_loss_offset", period)
        )
        life_insurance_benefits = tax_unit.sum(
            head_or_spouse * person("life_insurance_benefits", period)
        )
        csrs_pay = person("csrs_retirement_pay", period)
        csrs_income = tax_unit.sum(head_or_spouse * csrs_pay)
        csrs_exclusion = tax_unit.sum(
            head_or_spouse * min_(csrs_pay, p.csrs_income_exclusion)
        )

        income_before_death_benefits = (
            adjusted_gross_income
            + above_the_line_deductions
            - taxable_social_security
            + p.benefit_income_rate * half_counted_benefits
            + tax_exempt_income
            + pa_1000_line_11_income
            - gambling_loss_offset
            + csrs_income
            - csrs_exclusion
        )
        own_income = max_(
            0,
            income_before_death_benefits
            + max_(0, life_insurance_benefits - p.death_benefit_exclusion),
        )

        # PA-1000 counts a spouse's income while they live with the claimant,
        # even when they file separate federal returns.
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        separate_head = person("is_tax_unit_head", period) & tax_unit.project(separate)
        marital_unit = person.marital_unit
        household_id = person.household.reference_entity.members_entity_id
        tax_unit_id = tax_unit.members_entity_id
        cohabiting_separate_head = (
            separate_head
            & (marital_unit.nb_persons() == 2)
            & (marital_unit.sum(separate_head) == 2)
            & (marital_unit.min(household_id) == marital_unit.max(household_id))
            & (marital_unit.min(tax_unit_id) != marital_unit.max(tax_unit_id))
        )
        # Spouses cannot offset each other's losses. Apply the death benefit
        # exclusion once to their combined payments on the rebate claim.
        couple_income = marital_unit.sum(
            separate_head * tax_unit.project(max_(0, income_before_death_benefits))
        )
        couple_death_benefits = marital_unit.sum(
            separate_head * tax_unit.project(life_insurance_benefits)
        )
        couple_income += max_(0, couple_death_benefits - p.death_benefit_exclusion)
        return where(
            tax_unit.any(cohabiting_separate_head),
            tax_unit.sum(cohabiting_separate_head * couple_income),
            own_income,
        )
