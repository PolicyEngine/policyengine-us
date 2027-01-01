from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    dependent_uc_exclusion,
    gross_capital_gains,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.irs_gross_income import (
    own_gross_income,
)


def _cents(amount):
    return np.round(amount.astype(np.float64), 2)


def _total(person, period, sources):
    total = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        total += _cents(person(source, period))
    return total


def _gross_income_without_social_security(tax_unit, period, parameters):
    # Through $50,080, storage error per person is below $0.0030 for the
    # sources together and $0.0020 for the total. Rounding the model's
    # gross income in float64 recovers the cent and respects reforms.
    # Taxable Social Security can end in half a cent, so subtract first.
    person = tax_unit.members
    inputs = tax_unit.simulation.input_variables
    if "adjusted_gross_income" in inputs:
        return _cents(
            tax_unit("adjusted_gross_income", period).astype(np.float64)
            + tax_unit("above_the_line_deductions", period)
            - tax_unit("tax_unit_taxable_social_security", period)
        )
    # Taking taxable Social Security out of the stored total can lose the cent,
    # so use the sum of its sources. An entered or reformed total, or that of
    # someone who isn't on the return, differs from the sum by more and stays.
    stored = person("irs_gross_income", period).astype(np.float64)
    summed = own_gross_income(person, period, parameters)
    own = where(np.abs(summed - stored) < 0.005, summed, stored)
    gross = tax_unit.sum(_cents(own - person("taxable_social_security", period)))
    if has_input_for_period(tax_unit.simulation, "irs_gross_income", period):
        # An entered gross income holds all taxable benefits of the return, but
        # another home's entry can leave a zero as a person's own share.
        shares = tax_unit.sum(person("taxable_social_security", period))
        benefits = tax_unit("tax_unit_taxable_social_security", period)
        gross -= max_(0, _cents(benefits - shares))
        # Gross income includes its taxable benefits, so the rest can't be
        # negative. A zero left by another home's entry must not make it so.
        gross = max_(0, gross)
    if parameters(period).gov.contrib.ubi_center.basic_income.taxable:
        gross += _cents(tax_unit("filer_basic_income", period))
    return gross


class pa_property_tax_or_rent_rebate_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Pennsylvania Property Tax/Rent Rebate income"
    unit = USD
    definition_period = YEAR
    reference = (
        # 53 P.S. 6926.1303, "Income" definition; the PA-1000 line 11 entries
        # rest on it.
        "https://www.legis.state.pa.us/WU01/LI/LI/US/HTM/2006/1/0001..HTM",
        # PDF pages 3, 7-9
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "2025_pa-1000_inst.pdf#page=3",
        # PDF pages 38 and 40 (line 11b: net gambling and lottery winnings)
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "dfo-03.pdf#page=38",
    )
    defined_for = StateCode.PA

    def formula(tax_unit, period, parameters):
        """Count the claimant's income and the spouse's income while living together."""
        p = parameters(period).gov.states.pa.tax.property.property_tax_or_rent_rebate
        person = tax_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        gross_income = _gross_income_without_social_security(
            tax_unit, period, parameters
        )
        # pa_ssp includes the Supplement for Personal Needs for Medicaid
        # facility residents. The PA-1000 does not say whether it counts as SSP.
        half_counted_benefits = _total(
            person, period, ["social_security", "ssi", "pa_ssp", "railroad_benefits"]
        )
        tax_exempt_income = _total(
            person,
            period,
            [
                "tax_exempt_interest_income",
                "tax_exempt_pension_income",
                "tax_exempt_retirement_distributions",
            ],
        )
        pa_1000_line_11_income = _total(
            person,
            period,
            [
                # Line 11c: alimony that federal adjusted gross income
                # leaves out, so alimony counts once.
                "pa_property_tax_or_rent_rebate_nontaxable_alimony",
                "workers_compensation",
                # The taxable part is already in adjusted_gross_income.
                "tax_exempt_disability_benefits",
                # Line 11d: cash public assistance. tanf_person is each
                # member's per capita share of the unit's TANF; the per
                # capita split approximates leaving out the children's
                # share, since no source says how to split a family grant.
                "general_assistance",
                "tanf_person",
            ],
        )
        # Line 11a counts gross wages. Federal adjusted gross income leaves out
        # these elective deferrals but floors wages less deferrals at zero, so
        # the add-back stops at each person's wages.
        elective_deferrals = _total(
            person,
            period,
            ["traditional_401k_contributions", "traditional_403b_contributions"],
        )
        elective_deferral_add_back = min_(
            elective_deferrals, _cents(person("employment_income", period))
        )
        # Line 11b counts net gambling and lottery winnings: losses offset the
        # winnings but may not exceed them. The winnings are already in
        # federal adjusted gross income.
        gambling_loss_offset = _cents(person("pa_gambling_loss_offset", period))
        insurance_proceeds = max_(0, _cents(person("life_insurance_benefits", period)))
        reported_deaths = _cents(
            person("pa_property_tax_or_rent_rebate_death_benefits", period)
        )
        death_payments = where(reported_deaths < 0, insurance_proceeds, reported_deaths)
        reported_overlap = _cents(
            person("pa_property_tax_or_rent_rebate_death_benefits_overlap", period)
        )
        overlap = where(
            reported_overlap < 0,
            where(death_payments <= insurance_proceeds, death_payments, 0),
            reported_overlap,
        )
        non_death_proceeds = insurance_proceeds - min_(
            max_(0, overlap), min_(insurance_proceeds, death_payments)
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
            amount = _cents(person(source, period))
            business_income = business_income + amount
            positive_business_income = positive_business_income + max_(0, amount)
        countable_business = max_(0, business_income)
        csrs_pay = _cents(person("csrs_retirement_pay", period))
        person_adjustment = (
            p.benefit_income_rate * half_counted_benefits
            + tax_exempt_income
            + pa_1000_line_11_income
            + elective_deferral_add_back
            - gambling_loss_offset
            - (positive_business_income - countable_business)
            + non_death_proceeds
            + csrs_pay
            - min_(csrs_pay, p.csrs_income_exclusion)
        )
        income_before_death_benefits = gross_income + tax_unit.sum(
            head_or_spouse * person_adjustment
        )

        head = person("is_tax_unit_head", period)
        marital_unit = person.marital_unit
        household_id = person.household.reference_entity.members_entity_id
        tax_unit_id = tax_unit.members_entity_id
        same_household_couple = (
            (marital_unit.nb_persons() == 2)
            & marital_unit.any(head)
            & (marital_unit.min(household_id) == marital_unit.max(household_id))
        )
        same_return = marital_unit.min(tax_unit_id) == marital_unit.max(tax_unit_id)
        # Joint returns already include both incomes. Use the spouse's
        # timing entries even when the couple lived apart all year.
        joint_spouse = same_household_couple & same_return & head_or_spouse & ~head
        linked_across_returns = (
            same_household_couple
            & ~same_return
            & ~marital_unit("marital_unit_lived_apart", period)
        )
        cross_return_head = linked_across_returns & head

        # Remove while-apart business income or loss before flooring line 10.
        income_while_apart = _cents(
            person("pa_property_tax_or_rent_rebate_income_while_apart", period)
        )
        reported_business_while_apart = _cents(
            person("pa_property_tax_or_rent_rebate_business_income_while_apart", period)
        )
        business_while_apart = where(
            reported_business_while_apart == 0,
            min_(0, income_while_apart),
            reported_business_while_apart,
        )
        business_adjustment = (
            max_(0, business_income - business_while_apart) - countable_business
        )
        # PA-1000 line 8 floors each owner's net result after excluding
        # sales while apart. A loss cannot offset another income category.
        capital_gains = _cents(person("capital_gains", period))
        sales_while_apart = _cents(
            person("pa_property_tax_or_rent_rebate_property_sales_while_apart", period)
        )
        sales_adjustment = max_(0, capital_gains - sales_while_apart) - max_(
            0, capital_gains
        )
        adjustment_while_together = (
            business_adjustment + sales_adjustment - max_(0, income_while_apart)
        )
        death_benefits_while_together = max_(
            0,
            death_payments
            - max_(
                0,
                _cents(
                    person(
                        "pa_property_tax_or_rent_rebate_death_benefits_while_apart",
                        period,
                    )
                ),
            ),
        )
        own_death_benefits = tax_unit.sum(
            head_or_spouse
            * where(joint_spouse, death_benefits_while_together, death_payments)
        )
        own_income = max_(
            0,
            income_before_death_benefits
            + tax_unit.sum(joint_spouse * adjustment_while_together)
            + max_(0, own_death_benefits - p.death_benefit_exclusion),
        )

        # A linked spouse claimed as someone else's dependent contributes their
        # own income, independent of the income reported on that return.
        nonfiling_spouse = linked_across_returns & ~head_or_spouse
        nonfiler_income = 0
        if np.any(nonfiling_spouse):
            nonfiler_income = (
                _cents(
                    person("dependent_gross_income", period).astype(np.float64)
                    # Pennsylvania counts compensation excluded under IRC 85(c).
                    + dependent_uc_exclusion(person, period, parameters)
                    - person("dependent_taxable_social_security", period)
                )
                # Lines 9 and 10 take net rental and business income.
                - _cents(person("dependent_gross_income_expense_add_back", period))
                # Line 8 nets one owner's gains and losses, but a net loss
                # there can't reduce other income. The dependent's gross
                # income counts gains before losses.
                - _cents(gross_capital_gains(person, period))
                + max_(0, capital_gains)
                # Section 1303 counts "All income from whatever source
                # derived". The dependent's gross income leaves out these
                # benefits. A filer's are in adjusted_gross_income.
                + max_(0, _cents(person("taxable_dependent_care_benefits", period)))
                + person_adjustment
            )
        annual_income = where(
            head,
            tax_unit.project(income_before_death_benefits),
            where(nonfiling_spouse, nonfiler_income, 0),
        )
        income_while_together = linked_across_returns * max_(
            0, annual_income + adjustment_while_together
        )
        death_while_together = linked_across_returns * death_benefits_while_together
        claim_income = (
            max_(0, annual_income)
            + marital_unit.sum(income_while_together)
            - income_while_together
            + max_(
                0,
                death_payments
                + marital_unit.sum(death_while_together)
                - death_while_together
                - p.death_benefit_exclusion,
            )
        )
        return where(
            tax_unit.any(cross_return_head),
            tax_unit.sum(cross_return_head * claim_income),
            own_income,
        )
