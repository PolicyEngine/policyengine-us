from policyengine_us.model_api import *


class ma_tafdc_infant_benefit(Variable):
    value_type = float
    unit = USD
    entity = Person
    label = "Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) infant benefit"
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-705-600"
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        eligible_infant = person("ma_tafdc_eligible_infant", period)
        # Per 106 CMR 704.236, a teen parent's parents and their other
        # dependents are not in the teen parent's filing unit. This is zero
        # for a member left out of the unit in every month; ma_tafdc_if_claimed
        # pays it only in the months the member is in the unit.
        months_excluded = person(
            "ma_tafdc_excluded_from_teen_parent_unit", period, options=[ADD]
        )
        in_unit = months_excluded < MONTHS_IN_YEAR
        p = parameters(period).gov.states.ma.dta.tcap.tafdc
        return (eligible_infant & in_unit) * p.infant_amount
