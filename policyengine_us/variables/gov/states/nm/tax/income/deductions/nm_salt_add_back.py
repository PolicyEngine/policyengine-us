from policyengine_us.model_api import *


class nm_salt_add_back(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Mexico salt addback"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/1afc56af-ea90-4d48-82e5-1f9aeb43255a/PITbook2022.pdf#page=28",
        "https://law.justia.com/codes/new-mexico/chapter-7/article-2/section-7-2-2/",
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/1afc56af-ea90-4d48-82e5-1f9aeb43255a/PITbook2022.pdf#page=28",
        "https://realfile.tax.newmexico.gov/2025pit-1-ins.pdf#page=24",
    )
    defined_for = StateCode.NM

    def formula(tax_unit, period, parameters):
        itemizes = tax_unit("tax_unit_itemizes", period)
        p = parameters(period).gov.irs.deductions

        # tax/income, federal Schedule A, line 5a. 1
        salt_sales_or_income = tax_unit("state_and_local_sales_or_income_tax", period)
        # Schedule A line 5d includes lines 5a, 5b, and 5c.
        total_salt = tax_unit("salt", period)
        # The worksheet rounds the share to four decimal places.
        scaled_ratio = np.divide(
            salt_sales_or_income.astype(np.float64) * 10_000,
            total_salt,
            out=np.zeros_like(total_salt, dtype=np.float64),
            where=total_salt != 0,
        )
        salt_ratio = np.floor(scaled_ratio + 0.5) / 10_000

        # Schedule A line 5e is the deduction after the federal limit.
        salt_claimed = tax_unit("salt_deduction", period)

        # 5 = salt_claimed * salt_ratio
        # 6 = min(5, 4)
        salt = min_(salt_claimed * salt_ratio, salt_claimed)

        standard_deduction = tax_unit("standard_deduction", period)
        itm_deds_less_salt = tax_unit("itemized_deductions_less_salt", period)
        us_itemized_deductions = itm_deds_less_salt + salt_claimed
        if p.itemized.limitation.obbb.applies:
            # From 2026, compare the allowed federal total, net of the
            # section 68 reduction, with the standard deduction.
            us_itemized_deductions = tax_unit(
                "itemized_taxable_income_deductions", period
            )
        item_deds = max_(us_itemized_deductions - standard_deduction, 0)

        nm_item = min_(salt, item_deds)
        return where(itemizes, nm_item, 0)
