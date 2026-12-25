from policyengine_us.model_api import *


class nm_ui_dependent_allowance(Variable):
    value_type = float
    entity = Person
    label = "New Mexico UI dependent allowance"
    unit = USD
    definition_period = YEAR
    defined_for = "nm_ui_monetarily_eligible"
    reference = (
        "https://nmonesource.com/nmos/nmsa/en/4425/1/document.do#page=9",
        "https://nmonesource.com/nmos/nmac/en/18046/1/document.do#page=296",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nm.dws.unemployment_insurance.dependents
        tax_unit = person.tax_unit
        ages = tax_unit.members("age", period.this_year)
        dependents = tax_unit.members("is_tax_unit_dependent", period)
        qualifying_children = tax_unit.sum(dependents & (ages < p.child_age_limit))
        # NMSA § 51-1-4(C) pays the allowance to the individual who wholly or
        # mainly supports the child; 11.3.300.327 D(4) NMAC defines that as
        # furnishing more than half of the cost of support, and § 51-1-4(D)
        # lets only one spouse receive it for a child. As a proxy, give the
        # tax unit's qualifying children to the monetarily eligible head or
        # spouse with more base-period wages; a tie goes to the head.
        eligible = person("nm_ui_monetarily_eligible", period)
        base_period_wages = person("nm_ui_base_period_wages", period)
        is_head = person("is_tax_unit_head", period)
        is_spouse = person("is_tax_unit_spouse", period)
        eligible_head = is_head & eligible
        eligible_spouse = is_spouse & eligible
        head_eligible = tax_unit.sum(eligible_head) > 0
        spouse_eligible = tax_unit.sum(eligible_spouse) > 0
        head_wages = tax_unit.sum(eligible_head * base_period_wages)
        spouse_wages = tax_unit.sum(eligible_spouse * base_period_wages)
        spouse_receives = spouse_eligible & (
            ~head_eligible | (spouse_wages > head_wages)
        )
        receives = (eligible_head & ~spouse_receives) | (
            eligible_spouse & spouse_receives
        )
        claimant_children = where(receives, qualifying_children, 0)
        child_amount = min_(claimant_children, p.max_children) * p.amount_per_child
        wba = person("nm_ui_weekly_benefit_amount", period)
        return np.floor(min_(child_amount, p.wba_cap * wba))
