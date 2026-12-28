from policyengine_us.model_api import *


class mi_standard_home_heating_credit_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the Michigan home heating standard credit"
    definition_period = YEAR
    defined_for = StateCode.MI
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-527a",
        # TY2025 MI-1040CR-7 instructions: lines 36-38 and Table A
        # PDF pages 9, 12
        "https://taxsim.nber.org/historical_state_tax_forms/MI/2025/MI-1040CR-7%20Book.pdf#page=9",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mi.tax.income.credits.home_heating
        # Table A sets the income ceiling by the exemptions on line 16h,
        # including the special exemptions, not by tax unit size.
        exemptions = tax_unit("mi_exemptions_count", period)
        base_ceiling = p.standard.income_ceiling.base.calc(exemptions)
        additional_exemptions = max_(exemptions - p.additional_exemption.limit, 0)
        ceiling = (
            base_ceiling
            + additional_exemptions * p.standard.income_ceiling.additional_exemption
        )
        # The instructions allow the standard credit only if total household
        # resources are less than the ceiling.
        household_resources = tax_unit("mi_household_resources", period)
        return household_resources < ceiling
