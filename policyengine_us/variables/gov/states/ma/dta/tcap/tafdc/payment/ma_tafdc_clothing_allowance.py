from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class ma_tafdc_clothing_allowance(Variable):
    value_type = float
    unit = USD
    entity = Person
    label = "Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) clothing allowance"
    definition_period = YEAR
    reference = (
        "https://www.masslegalservices.org/content/75-how-much-will-you-get-each-month",
        "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/BEACON5/!SSL!/WebHelp/ScheduledMailings/SMP_Cloth_Allow.htm",
        "https://www.mass.gov/lists/transitional-aid-to-families-with-dependent-children-tafdc-table-of-need-and-payment-standards-704410-704420",
    )
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        eligible_child = person("ma_tafdc_eligible_dependent", period)
        # DTA pays the allowance for each child under age 19 receiving TAFDC,
        # and the Table of Need and Payment Standards (106 CMR 704.410 and
        # 704.420) adds it for "each eligible applicant or client under age
        # 19". A minor parent with a child in the household is such a client,
        # in their own unit or their parents', whether or not they are a tax
        # dependent.
        age = person("age", period)
        minor_parent = (age < person("ma_tafdc_age_limit", period)) & (
            linked_child_count(person, period) > 0
        )
        # Per 106 CMR 704.236, a teen parent's parents and their other
        # dependents are not in the teen parent's filing unit. This is zero
        # for a member left out of the unit in every month; ma_tafdc_if_claimed
        # pays it only in the months the member is in the unit.
        months_excluded = person(
            "ma_tafdc_excluded_from_teen_parent_unit", period, options=[ADD]
        )
        in_unit = months_excluded < MONTHS_IN_YEAR
        p = parameters(period).gov.states.ma.dta.tcap.tafdc
        return ((eligible_child | minor_parent) & in_unit) * p.clothing_allowance
