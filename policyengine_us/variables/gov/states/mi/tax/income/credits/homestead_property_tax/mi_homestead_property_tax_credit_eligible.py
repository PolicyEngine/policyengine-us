from policyengine_us.model_api import *


class mi_homestead_property_tax_credit_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the Michigan homestead property tax credit"
    definition_period = YEAR
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-508",
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-520",
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2022/MI-1040CR.pdf#page=1",
        "https://www.legislature.mi.gov/Publications/TaxpayerGuide.pdf#page=16",
    )
    defined_for = StateCode.MI

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mi.tax.income.credits.homestead_property_tax
        taxable = tax_unit.members("mi_homestead_taxable_value", period)
        assessed = tax_unit.members("assessed_property_value", period)
        # Uprating can scale the -1 marker for a missing share.
        property_value = tax_unit.sum(where(taxable < 0, assessed, taxable))
        property_value_eligible = property_value <= p.property_value_limit
        household_resources_eligible = (
            tax_unit("mi_household_resources", period) <= p.household_resources_limit
        )
        return property_value_eligible & household_resources_eligible
