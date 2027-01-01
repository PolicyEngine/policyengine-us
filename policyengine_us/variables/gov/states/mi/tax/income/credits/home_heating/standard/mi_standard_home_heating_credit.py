from policyengine_us.model_api import *


class mi_standard_home_heating_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Michigan standard home heating credit amount"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://web.archive.org/web/20230926141111/https://www.michigan.gov/taxes/iit/accordion/credits/table-a-2022-home-heating-credit-mi-1040cr-7-standard-allowance",
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-527a",
        "https://web.archive.org/web/20260218211009/https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2025/MI-1040CR-7-Book.pdf?rev=e4ba4fedc63942e48442037517312d4a&hash=AF396E577B1932DF55BFD7F22D7EF06A#page=10",
    )
    defined_for = "mi_standard_home_heating_credit_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mi.tax.income.credits.home_heating
        claimants = max_(
            tax_unit("mi_home_heating_credit_claimants_sharing_home", period), 1
        )
        extra_exemptions = max_(tax_unit("mi_exemptions_count", period) - 1, 0)

        def allowance(exemptions):
            additional = max_(exemptions - p.additional_exemption.limit, 0)
            return (
                p.standard.base.calc(exemptions)
                + additional * p.additional_exemption.amount
            )

        # MI-1040CR-7, Shared Housing Standard Allowance (p. 5). Divide
        # the personal allowance and keep this return's full increment.
        shared = allowance(claimants)
        increment = allowance(claimants + extra_exemptions) - shared
        increased_base = shared / claimants + increment
        # TY2025 line 37
        household_resources = tax_unit("mi_household_resources", period)
        reduced_household_resources = household_resources * p.standard.reduction_rate
        # TY2025 line 38
        reduced_base = max_(increased_base - reduced_household_resources, 0)
        # TY2025 line 39: heating costs included in rent halve the standard
        # credit (MCL 206.527a(1)(c)(i)).
        heat_in_rent = tax_unit("mi_home_heating_credit_heat_included_in_rent", period)
        return where(
            heat_in_rent,
            reduced_base * p.standard.included_heating_cost_rate,
            reduced_base,
        )
