from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_dependent_allowance import parent_id_links


class ri_ui_dependent_allowance(Variable):
    value_type = float
    entity = Person
    label = "Rhode Island UI full weekly dependents' allowance before rounding"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-6.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-14.htm",
    )
    defined_for = StateCode.RI

    def formula(person, period, parameters):
        ui = parameters(period).gov.states.ri.dlt.unemployment_insurance
        p = ui.dependents
        wba = person("ri_ui_weekly_benefit_amount", period)
        tax_unit = person.tax_unit
        # § 28-44-6(b)(1) includes minor children and court-appointed wards.
        # Keep a possible child when the parent links are inconclusive.
        person_age = person("age", period.this_year)
        dependent = person("is_tax_unit_dependent", period)
        names_filer, names_others = parent_id_links(
            person, period, count_open_links=True
        )
        ward = person("ri_ui_court_appointed_ward", period)
        minor = person_age < p.child_age_limit
        own_minor = dependent & minor & (~names_others | ward)
        # § 28-44-6(b)(2) covers adult children incapable of earning wages.
        incapable = person("is_permanently_and_totally_disabled", period) & (
            person("employment_income_before_lsr", period) <= 0
        )
        own_adult = dependent & ~minor & names_filer & incapable
        count_in_unit = tax_unit.sum(own_minor | own_adult)
        # Both natural parents can be named for a stepchild. Use the
        # claimant's own-child count only when there is one possible child.
        first = person("parent_1_id", period)
        second = person("parent_2_id", period)
        both_named = (first != 0) & (second != 0) & (first != second)
        sole_stepchild = (
            (person("own_children_in_household", period) == 1)
            & (tax_unit.sum(dependent) == 1)
            & tax_unit.any(dependent & minor & both_named)
        )
        count_in_unit = max_(count_in_unit, sole_stepchild)
        # § 28-44-6(b)(1) pays the allowance to an individual to whom benefits
        # are payable, for that individual's own children, and (b)(5) lets
        # only one claimant take each dependent. A person claims when
        # monetarily eligible, unemployed past the waiting week, and earning
        # less than the weekly benefit rate, which a week needs to serve as
        # the waiting week (§ 28-44-14(a)) and which leaves a weekly benefit
        # payable. Both a claiming head and spouse need the unrounded full
        # allowance so it can transfer after the head's payable weeks.
        eligible = person("ri_ui_monetarily_eligible", period)
        weeks = person("weeks_unemployed", period)
        earnings = person("ri_ui_gross_weekly_earnings", period)
        claiming = eligible & (weeks > ui.waiting_weeks) & (earnings < wba)
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        receives = (head | spouse) & claiming
        count = where(receives, min_(count_in_unit, p.maximum_dependents), 0)
        per_dependent = max_(p.per_dependent_min, p.per_dependent_rate * wba)
        cap = max_(p.maximum_amount, p.maximum_rate * wba)
        return min_(count * per_dependent, cap)
