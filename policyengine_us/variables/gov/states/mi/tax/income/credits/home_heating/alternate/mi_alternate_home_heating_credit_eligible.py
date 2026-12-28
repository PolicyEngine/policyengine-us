from policyengine_us.model_api import *


class mi_alternate_home_heating_credit_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the Michigan alternate home heating credit"
    definition_period = YEAR
    defined_for = StateCode.MI
    reference = (
        "https://web.archive.org/web/20220523121258/https://www.michigan.gov/-/media/Project/Websites/taxes/2022RM/IIT/MI-1040CR7.pdf?rev=84f72df3f8664b96903aa6b655dc34d2",
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-527a",
        "https://www.michigan.gov/taxes/iit/tax-guidance/credits-exemptions/home-heating-credit/table-b-home-heating-credit-mi-1040cr-7-alternate-credit-computation",
    )

    def formula(tax_unit, period, parameters):
        # TY2025 MI-1040CR-7 lines 40-43 (Michigan renumbers the form between
        # years): heat included with rent bars the alternate credit.
        heat_not_in_rent = ~tax_unit(
            "mi_home_heating_credit_heat_included_in_rent", period
        )
        household_resources = tax_unit("mi_household_resources", period)
        exemptions = tax_unit("mi_exemptions_count", period)

        p = parameters(period).gov.states.mi.tax.income.credits.home_heating.alternate
        resource_cap = p.household_resources.cap.calc(exemptions)
        # MCL 206.527a(1)(c)(ii): resources that "do not exceed" the cap
        # qualify, so a claimant exactly at the cap is eligible.
        resource_eligible = household_resources <= resource_cap
        return heat_not_in_rent & resource_eligible
