from policyengine_us.model_api import *


class ri_ui_dependent_allowance(Variable):
    value_type = float
    entity = Person
    label = "Rhode Island UI weekly dependent allowance"
    unit = USD
    definition_period = YEAR
    reference = "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-6.htm"
    defined_for = StateCode.RI

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ri.dlt.unemployment_insurance.dependents
        wba = person("ri_ui_weekly_benefit_amount", period)
        tax_unit = person.tax_unit
        age = tax_unit.members("age", period.this_year)
        dependent = tax_unit.members("is_tax_unit_dependent", period)
        count_in_unit = tax_unit.sum(dependent & (age < p.child_age_limit))
        # § 28-44-6(b)(1) pays the claimant for the claimant's own children,
        # and (b)(5) lets only one claimant take each dependent. Give the
        # count to the head if monetarily eligible, otherwise to an eligible
        # spouse.
        eligible = person("ri_ui_monetarily_eligible", period)
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        receives = where(tax_unit.any(head & eligible), head, spouse & eligible)
        count = where(receives, min_(count_in_unit, p.maximum_dependents), 0)
        per_dependent = max_(p.per_dependent_min, p.per_dependent_rate * wba)
        cap = max_(p.maximum_amount, p.maximum_rate * wba)
        return np.floor(min_(count * per_dependent, cap))
