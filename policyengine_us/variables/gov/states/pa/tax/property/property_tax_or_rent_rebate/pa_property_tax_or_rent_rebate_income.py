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
        # PDF pages 38 and 40
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "dfo-03.pdf#page=38",
    )
    defined_for = StateCode.PA

    def formula(tax_unit, period, parameters):
        """Count co-resident spouses' full-year income across tax units by default.

        When supplied, amounts earned or received while apart reduce the
        spouse's contribution to the claimant's income.
        """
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
        death_payments = max_(
            0, person("pa_property_tax_or_rent_rebate_death_benefits", period)
        )
        death_benefits = tax_unit.sum(head_or_spouse * death_payments)
        non_death_proceeds = tax_unit.sum(
            head_or_spouse
            * max_(0, person("life_insurance_benefits", period) - death_payments)
        )
        # Line 10 nets business sources for each owner and floors that category
        # at zero. Replace the separate positive amounts in federal gross income.
        business_income = positive_business_income = 0
        for source in (
            "self_employment_income",
            "sstb_self_employment_income",
            "farm_operations_income",
            "partnership_s_corp_income",
        ):
            amount = person(source, period)
            business_income = business_income + amount
            positive_business_income = positive_business_income + max_(0, amount)
        business_loss_offset = tax_unit.sum(
            head_or_spouse * (positive_business_income - max_(0, business_income))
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
            - business_loss_offset
            + non_death_proceeds
            + csrs_income
            - csrs_exclusion
        )
        own_income = max_(
            0,
            income_before_death_benefits
            + max_(0, death_benefits - p.death_benefit_exclusion),
        )

        # PA-1000 includes a co-resident spouse even if they file no return.
        head = person("is_tax_unit_head", period)
        marital_unit = person.marital_unit
        household_id = person.household.reference_entity.members_entity_id
        tax_unit_id = tax_unit.members_entity_id
        cohabiting_head = (
            head
            & (marital_unit.nb_persons() == 2)
            & (marital_unit.sum(head) == 2)
            & (marital_unit.min(household_id) == marital_unit.max(household_id))
            & (marital_unit.min(tax_unit_id) != marital_unit.max(tax_unit_id))
        )
        # Count the claimant's full income and only the spouse's income while
        # living together. Floor each person's income before combining it.
        annual_income = cohabiting_head * tax_unit.project(
            max_(0, income_before_death_benefits)
        )
        annual_death_benefits = cohabiting_head * tax_unit.project(death_benefits)
        income_while_apart = min_(
            max_(
                0, person("pa_property_tax_or_rent_rebate_income_while_apart", period)
            ),
            annual_income,
        )
        death_benefits_while_apart = min_(
            max_(
                0,
                person(
                    "pa_property_tax_or_rent_rebate_death_benefits_while_apart", period
                ),
            ),
            annual_death_benefits,
        )
        claim_income = (
            marital_unit.sum(annual_income - income_while_apart) + income_while_apart
        )
        claim_death_benefits = (
            marital_unit.sum(annual_death_benefits - death_benefits_while_apart)
            + death_benefits_while_apart
        )
        claim_income += max_(0, claim_death_benefits - p.death_benefit_exclusion)
        return where(
            tax_unit.any(cohabiting_head),
            tax_unit.sum(cohabiting_head * claim_income),
            own_income,
        )
