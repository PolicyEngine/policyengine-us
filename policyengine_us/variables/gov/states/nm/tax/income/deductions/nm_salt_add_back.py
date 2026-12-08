from policyengine_us.model_api import *


class nm_salt_add_back(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Mexico salt addback"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://realfile.tax.newmexico.gov/Income%20Tax%20Act.pdf#page=9",
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/1afc56af-ea90-4d48-82e5-1f9aeb43255a/PITbook2022.pdf#page=28",
        "https://realfile.tax.newmexico.gov/2025pit-1-ins.pdf#page=24",
    )
    defined_for = StateCode.NM

    def formula(tax_unit, period, parameters):
        itemizes = tax_unit("tax_unit_itemizes", period)
        salt_sales_or_income = tax_unit("state_and_local_sales_or_income_tax", period)
        # Schedule A line 5d includes both lines for property tax.
        total_salt = tax_unit("salt", period)
        # Worksheet line 3 rounds the share to four decimal places.
        salt_ratio = np.zeros_like(total_salt)
        mask = total_salt != 0
        salt_ratio[mask] = np.round(
            salt_sales_or_income[mask].astype(np.float64) / total_salt[mask], 4
        )

        # Worksheet line 4 is Schedule A line 5e after the federal phase-down.
        salt_claimed = min_(tax_unit("salt_cap", period), total_salt)

        # 5 = salt_claimed * salt_ratio
        # 6 = min(5, 4)
        salt = min_(salt_claimed * salt_ratio, salt_claimed)

        standard_deduction = tax_unit("standard_deduction", period)
        # Worksheet line 8 uses the allowed itemized total on the federal return.
        simulation = tax_unit.simulation
        limitation = parameters(period).gov.irs.deductions.itemized.limitation
        if (
            not limitation.applies
            and has_input_for_period(
                simulation, "itemized_deductions_less_salt", period
            )
            and not has_input_for_period(
                simulation, "itemized_taxable_income_deductions", period
            )
            and not has_input_for_period(
                simulation, "total_itemized_taxable_income_deductions", period
            )
        ):
            # Use a reported non-SALT subtotal if no federal total was supplied.
            us_itemized_deductions = tax_unit(
                "itemized_deductions_less_salt", period
            ) + tax_unit("salt_deduction", period)
        else:
            us_itemized_deductions = tax_unit(
                "itemized_taxable_income_deductions", period
            )
        item_deds = max_(us_itemized_deductions - standard_deduction, 0)

        nm_item = min_(salt, item_deds)
        return where(itemizes, nm_item, 0)
