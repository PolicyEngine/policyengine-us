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
        "https://realfile.tax.newmexico.gov/2025pit-rc-ins.pdf#page=4",
    )
    # 7-2-7.6. 2021 INCOME TAX REBATE
    # SECTION II: LOW INCOME COMPREHENSIVE TAX REBATE
    defined_for = StateCode.NM

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nm.tax.income.rebates.low_income

        # PIT-RC lines 13-14 use both spouses' income for the row, but
        # line 2h counts exemptions on this return. Add in whole cents so
        # stored float32 amounts at a table boundary stay on that row.
        income = tax_unit("nm_modified_gross_income", period)
        cents = np.round(income.astype(np.float64) * 100)
        combined = joint_return_amount(tax_unit, period, cents)
        agi = where(combined == cents, income, combined / 100)
        exemptions = tax_unit(
            "nm_low_income_comprehensive_tax_rebate_exemptions", period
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
        # NMSA 7-2-14(A) allows the rebate only to a resident "who is not a
        # dependent of another individual"; on a joint return the spouse who
        # is not may still claim it (PIT-RC). The table starts at one
        # exemption.
        every_filer_dependent = tax_unit("every_filer_is_dependent_elsewhere", period)
        eligible = ~every_filer_dependent & (exemptions > 0)
        return where(eligible, rebate / divisor, 0)
