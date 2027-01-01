from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.tax.income._separate_returns import (
    joint_return_amount,
)


class nm_low_income_comprehensive_tax_rebate(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Mexico low income comprehensive tax rebate"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/1afc56af-ea90-4d48-82e5-1f9aeb43255a/PITbook2022.pdf#page=58",
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/1afc56af-ea90-4d48-82e5-1f9aeb43255a/PITbook2022.pdf#page=70",
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/856ebf4b-3814-49dd-8631-ebe579d6a42b/Personal%20Income%20Tax.pdf#page=67",
        "https://law.justia.com/codes/new-mexico/chapter-7/article-2/section-7-2-14/",
        # PDF pages 2 and 4.
        "https://realfile.tax.newmexico.gov/2025pit-rc-ins.pdf#page=2",
    )
    # 7-2-7.6. 2021 INCOME TAX REBATE
    # SECTION II: LOW INCOME COMPREHENSIVE TAX REBATE
    defined_for = StateCode.NM

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nm.tax.income.rebates.low_income

        # Add in whole cents to preserve income table boundaries.
        income = tax_unit("nm_modified_gross_income", period)
        cents = np.round(income.astype(np.float64) * 100)
        combined = joint_return_amount(tax_unit, period, cents)
        agi = where(combined == cents, income, combined / 100)
        exemptions = tax_unit(
            "nm_low_income_comprehensive_tax_rebate_exemptions", period
        )

        every_filer_dependent = tax_unit("every_filer_is_dependent_elsewhere", period)
        eligible = ~every_filer_dependent & (exemptions > 0)
        if period.start.year >= 2025:
            # PIT-RC Section 1, statements C and D must hold for the same filer.
            person = tax_unit.members
            months = person("is_incarcerated", period, options=[ADD])
            barred = months > p.max_inmate_months
            filer = person("is_tax_unit_head_or_spouse", period)
            dependent = person("claimable_as_dependent_on_another_return", period)
            claimant = filer & ~dependent
            eligible = eligible & ~(
                tax_unit.any(claimant & barred) & ~tax_unit.any(claimant & ~barred)
            )
        # NMSA 7-2-14(A) requires half the joint rebate, so add exemptions
        # as in 2022 PIT-RC line 3. The 2025 line 3 subtracts the spouse's.
        exemptions = joint_return_amount(
            tax_unit, period, where(every_filer_dependent, 0, exemptions)
        )

        rebate = select(
            [
                exemptions == 1,
                exemptions == 2,
                exemptions == 3,
                exemptions == 4,
                exemptions == 5,
            ],
            [
                p.amount.one_exemption.calc(agi, right=True),
                p.amount.two_exemptions.calc(agi, right=True),
                p.amount.three_exemptions.calc(agi, right=True),
                p.amount.four_exemptions.calc(agi, right=True),
                p.amount.five_exemptions.calc(agi, right=True),
            ],
            default=p.amount.six_exemptions.calc(agi, right=True),
        )

        filing_status = tax_unit("filing_status", period)
        divisor = where(
            filing_status == filing_status.possible_values.SEPARATE,
            p.divisor,
            1,
        )
        return where(eligible, rebate / divisor, 0)
