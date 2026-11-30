from policyengine_us.model_api import *


class nm_salt_add_back(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Mexico salt addback"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/856ebf4b-3814-49dd-8631-ebe579d6a42b/Personal%20Income%20Tax.pdf#page=19",
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/1afc56af-ea90-4d48-82e5-1f9aeb43255a/PITbook2022.pdf#page=28",
        "https://realfile.tax.newmexico.gov/2019pit-1-ins.pdf#page=22",
        "https://realfile.tax.newmexico.gov/2025pit-1-ins.pdf#page=24",
    )
    defined_for = StateCode.NM

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.irs.deductions
        salt_sales_or_income = tax_unit("state_and_local_sales_or_income_tax", period)
        total_salt = add(tax_unit, period, ["real_estate_taxes"]) + salt_sales_or_income
        salt_ratio = np.zeros_like(total_salt)
        mask = total_salt != 0
        salt_ratio[mask] = salt_sales_or_income[mask] / total_salt[mask]

        filing_status = tax_unit("filing_status", period)
        salt_cap = p.itemized.salt_and_real_estate.cap[filing_status]
        salt_claimed = min_(salt_cap, total_salt)
        return _apply_worksheet_limits(tax_unit, period, p, salt_claimed, salt_ratio)

    def formula_2019(tax_unit, period, parameters):
        p = parameters(period).gov
        deductions = p.states.nm.tax.income.deductions
        salt_sales_or_income = tax_unit("state_and_local_sales_or_income_tax", period)
        total_salt = tax_unit("salt", period)

        # Recover cents from the stored dollar amounts before rounding the ratio.
        income_or_sales_tax_cents = np.rint(salt_sales_or_income.astype(float) * 100)
        total_salt_cents = np.rint(total_salt.astype(float) * 100)
        scale = 10**deductions.salt_add_back_ratio_rounding_places
        scaled_ratio = np.divide(
            income_or_sales_tax_cents * scale,
            total_salt_cents,
            out=np.zeros_like(total_salt_cents),
            where=total_salt_cents > 0,
        )
        salt_ratio = np.floor(scaled_ratio + 0.5) / scale

        # Worksheet line 4 takes the allowed SALT from federal Schedule A line 5e.
        salt_claimed = tax_unit("nm_schedule_a_salt", period)
        return _apply_worksheet_limits(
            tax_unit, period, p.irs.deductions, salt_claimed, salt_ratio
        )


def _apply_worksheet_limits(tax_unit, period, irs_deductions, salt_claimed, salt_ratio):
    itemizes = tax_unit("tax_unit_itemizes", period)
    salt = min_(salt_claimed * salt_ratio, salt_claimed)

    standard_deduction = tax_unit("standard_deduction", period)
    if irs_deductions.itemized.limitation.obbb.applies:
        # Compare the federal total after the section 68 reduction.
        us_itemized_deductions = tax_unit("nm_itemized_deductions", period)
    else:
        itm_deds_less_salt = tax_unit("itemized_deductions_less_salt", period)
        us_itemized_deductions = itm_deds_less_salt + salt_claimed
    itemized_excess = max_(us_itemized_deductions - standard_deduction, 0)

    return where(itemizes, min_(salt, itemized_excess), 0)
