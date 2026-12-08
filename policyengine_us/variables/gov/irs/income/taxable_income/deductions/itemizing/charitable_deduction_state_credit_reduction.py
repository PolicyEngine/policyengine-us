from policyengine_us.model_api import *


class charitable_deduction_state_credit_reduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal charitable cash reduction for state and local tax credits"
    unit = USD
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/FR-2019-06-13/html/2019-12418.htm"
    documentation = (
        "Enter the cash contributions disallowed federally in the payment year. "
        "Combine state and local credits for each payment and exclude payments for "
        "which the combined credit is at most 15% of the payment. The default uses "
        "Arizona qualifying charity and foster care credits when gross cash gifts "
        "are reported and assumes the exception does not apply."
    )

    def formula_2025(tax_unit, period):
        current_credit = tax_unit(
            "az_charitable_contributions_credit_potential", period
        )
        paid_next_year = max_(
            tax_unit(
                "az_charitable_credit_contributions_paid_after_year_end",
                period,
            ),
            0,
        )
        prior_credit_reduction = tax_unit(
            "az_prior_year_charitable_credit_federal_reduction", period
        )
        cash_gifts = add(
            tax_unit,
            period,
            [
                "resolved_charitable_cash_donations_50_pct",
                "resolved_charitable_cash_donations_non_50_pct",
            ],
        )
        return min_(
            max_(current_credit - paid_next_year, 0) + max_(prior_credit_reduction, 0),
            max_(cash_gifts, 0),
        )
