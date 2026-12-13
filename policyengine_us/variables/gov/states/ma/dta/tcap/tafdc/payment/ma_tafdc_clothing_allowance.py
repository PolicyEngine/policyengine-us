from policyengine_us.model_api import *


class ma_tafdc_clothing_allowance(Variable):
    value_type = float
    unit = USD
    entity = Person
    label = "Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) clothing allowance"
    definition_period = MONTH
    reference = (
        "https://malegislature.gov/Laws/SessionLaws/Acts/2025/Chapter9",
        "https://www.mass.gov/lists/transitional-aid-to-families-with-dependent-children-tafdc-table-of-need-and-payment-standards-704410-704420",
    )
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ma.dta.tcap.tafdc
        # Line item 4403-2000 provides a one-time allowance for September.
        if period.start.month != p.clothing_allowance_payment_month:
            return 0

        eligible_child = person("ma_tafdc_eligible_dependent", period.this_year)
        return eligible_child * p.clothing_allowance
