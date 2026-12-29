from policyengine_us.model_api import *


class ma_tafdc_clothing_allowance(Variable):
    value_type = float
    unit = USD
    entity = Person
    label = "Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) clothing allowance"
    definition_period = MONTH
    reference = (
        "https://malegislature.gov/Laws/SessionLaws/Acts/2025/Chapter9",
        "https://www.masslegalservices.org/content/75-how-much-will-you-get-each-month",
        "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/BEACON5/!SSL!/WebHelp/ScheduledMailings/SMP_Cloth_Allow.htm",
        "https://www.mass.gov/lists/transitional-aid-to-families-with-dependent-children-tafdc-table-of-need-and-payment-standards-704410-704420",
    )
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ma.dta.tcap.tafdc
        # Line item 4403-2000 provides a one-time allowance for September.
        if period.start.month != p.clothing_allowance_payment_month:
            return 0

        # DTA pays the allowance for each child under age 19 receiving TAFDC,
        # and the Table of Need and Payment Standards (106 CMR 704.410 and
        # 704.420) adds it for "each eligible applicant and client under age
        # 19". So it is paid for each member of the unit under that age: the
        # dependent children, a pregnant member, and a young parent or
        # caretaker, in their own unit or their parents', whether or not they
        # are a tax dependent.
        eligible_child = person("ma_tafdc_eligible_dependent", period.this_year)
        pregnant = person("ma_tafdc_pregnancy_eligible", period.this_year)
        # A parent of a child in the household (from own_children_in_household
        # or a co-resident child's parent id), or the head or spouse of a tax
        # unit with an eligible dependent child, is that child's parent or
        # caretaker, so a parent is found without the child's parent id.
        caretaker = person(
            "is_tax_unit_head_or_spouse", period.this_year
        ) & person.tax_unit.any(eligible_child)
        parent_or_caretaker = person("is_parent", period.this_year) | caretaker
        under_age_limit = (
            person("age", period.this_year) < p.eligibility.age_limit.clothing_allowance
        )
        # Per 106 CMR 704.236, a teen parent's parents and their other
        # dependents are not in the teen parent's filing unit, so this is zero
        # for a member left out of the unit in the payment month.
        in_unit = ~person("ma_tafdc_excluded_from_teen_parent_unit", period)
        recipient = eligible_child | pregnant | parent_or_caretaker
        return (recipient & under_age_limit & in_unit) * p.clothing_allowance
