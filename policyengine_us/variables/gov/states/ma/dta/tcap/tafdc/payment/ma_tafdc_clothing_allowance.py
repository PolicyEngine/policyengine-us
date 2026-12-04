from policyengine_us.model_api import *


class ma_tafdc_clothing_allowance(Variable):
    value_type = float
    unit = USD
    entity = Person
    label = "Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) clothing allowance"
    definition_period = YEAR
    reference = (
        "https://www.masslegalservices.org/content/75-how-much-will-you-get-each-month"
    )
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        eligible_child = person("ma_tafdc_eligible_dependent", period)
        # Per 106 CMR 704.236, a teen parent's parents and their other
        # dependents are not in the teen parent's filing unit.
        excluded = person("ma_tafdc_excluded_from_teen_parent_unit", period)
        p = parameters(period).gov.states.ma.dta.tcap.tafdc
        return (eligible_child & ~excluded) * p.clothing_allowance
