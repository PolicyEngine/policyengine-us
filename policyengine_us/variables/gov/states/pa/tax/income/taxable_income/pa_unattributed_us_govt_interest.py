from policyengine_us.model_api import *


class pa_unattributed_us_govt_interest(Variable):
    value_type = float
    entity = TaxUnit
    label = "Pennsylvania unattributed interest on U.S. obligations"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.PA
    documentation = (
        "U.S. government interest reported for the tax unit in excess of all "
        "members' individual amounts. The model excludes this excess from "
        "PA taxable income and adds it back on Schedule SP line 2 without "
        "allocating it to either spouse for the forgiveness share."
    )
    reference = (
        # 2025 PA-40 instructions: a dependent files their own return.
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=4",
        # Schedule SP line 2 counts interest on U.S. obligations.
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40sp.pdf",
    )

    def formula(tax_unit, period, parameters):
        total = tax_unit("us_govt_interest", period)
        # Match the default total, including dependents, so their interest
        # cannot reappear as unattributed interest on the filer's return.
        attributed = add(tax_unit, period, ["us_govt_interest_person"])
        # Compare at the precision of the stored tax-unit total.
        return max_(0, total - attributed.astype(total.dtype))
