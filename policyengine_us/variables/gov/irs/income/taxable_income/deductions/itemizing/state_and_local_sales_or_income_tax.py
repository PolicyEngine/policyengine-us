from policyengine_us.model_api import *
from policyengine_us.tools.schedule_a_inputs import NO_REPORTED_TAX


class state_and_local_sales_or_income_tax(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "State and local sales or income tax"
    unit = USD

    def formula(tax_unit, period, parameters):
        combined = tax_unit("reported_state_and_local_sales_or_income_tax", period)
        has_combined_amount = combined != NO_REPORTED_TAX
        if has_combined_amount.all():
            return combined
        # Only sales or income tax can be itemized, but not both.
        income_tax = add(
            tax_unit, period, ["state_withheld_income_tax", "local_income_tax"]
        )
        sales_tax = add(tax_unit, period, ["state_sales_tax", "local_sales_tax"])
        elects_sales_tax = tax_unit("state_and_local_sales_tax_elected", period)
        return where(
            has_combined_amount,
            combined,
            where(elects_sales_tax, sales_tax, income_tax),
        )
