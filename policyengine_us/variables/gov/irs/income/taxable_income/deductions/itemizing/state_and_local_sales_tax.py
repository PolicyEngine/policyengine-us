from policyengine_us.model_api import *


class state_and_local_sales_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "State and local general sales taxes for the itemized deduction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "The state and local general sales taxes a filer who elects to deduct "
        "sales taxes enters on Schedule A, line 5a: the larger of actual sales "
        "taxes paid and the optional sales tax table amount plus sales taxes "
        "on specified major purchases. Not modeled: a married filer filing "
        "separately whose spouse uses the optional sales tax tables must also "
        "use the tables, so this amount can exceed what that filer may deduct."
    )
    reference = (
        # 26 U.S.C. 164(b)(5)(A) (election; actual amount) and (H) (tables
        # plus specified items).
        "https://www.law.cornell.edu/uscode/text/26/164#b_5",
        # Instructions for Schedule A, line 5a: actual expenses or the
        # optional sales tax tables, the sales tax deduction worksheet and the
        # married filing separately caution.
        # PDF pages 3-4
        "https://www.irs.gov/pub/irs-prior/i1040sca--2024.pdf#page=3",
        # PDF pages 3-4
        "https://www.irs.gov/pub/irs-prior/i1040sca--2025.pdf#page=3",
    )

    def formula(tax_unit, period, parameters):
        # Optional sales tax tables: worksheet line 8 adds the state table
        # amount (line 1), local general sales taxes (line 6) and sales taxes
        # on specified items (line 7).
        table_amount = add(
            tax_unit,
            period,
            ["state_sales_tax", "local_sales_tax", "major_purchase_sales_tax"],
        )
        # Filers may instead deduct the actual sales taxes they paid, which
        # already include any tax on major purchases.
        actual_amount = tax_unit("actual_state_and_local_sales_tax", period)
        return max_(table_amount, actual_amount)
