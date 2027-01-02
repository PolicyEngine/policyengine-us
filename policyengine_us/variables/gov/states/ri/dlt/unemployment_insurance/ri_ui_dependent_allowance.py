from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_dependent_allowance import (
    filers_share_marital_unit,
    parent_id_links,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    tax_unit_parent_indices,
)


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
        # A tax spouse can be inferred even for unmarried partners. In
        # separate marital units, keep the adult's own parent link.
        reported = person("own_children_in_household", period)
        parents = tax_unit_parent_indices(person, period)
        linked = np.concatenate([slot[own_adult] for slot in parents])
        direct_adults = np.bincount(linked[linked >= 0], minlength=person.count)
        separate = tax_unit.any(person("is_tax_unit_spouse", period)) & (
            ~filers_share_marital_unit(person, period)
        )
        adults = where(
            separate & (reported == 0), direct_adults, tax_unit.sum(own_adult)
        )
        # Both natural parents can be named for stepchildren. The reported
        # count must explain all possible children, excluding older relatives.
        first = person("parent_1_id", period)
        second = person("parent_2_id", period)
        both_named = (first != 0) & (second != 0) & (first != second)
        # A shared parent identifies a sibling. A child's own dependent
        # parent can identify another generation in the same return.
        candidates = dependent & minor & both_named & names_others & ~ward
        for slot in parents:
            candidates &= ~((slot >= 0) & dependent[slot])
        possible = np.zeros(person.count, dtype=int)
        steps = np.zeros(person.count, dtype=int)
        for member in group_member_indices(tax_unit):
            present = (member >= 0) & dependent[member]
            possible += present & (minor[member] | (person_age[member] < person_age))
            sibling = (
                (first != 0) & ((first == first[member]) | (first == second[member]))
            ) | (
                (second != 0) & ((second == first[member]) | (second == second[member]))
            )
            steps += present & candidates[member] & ~sibling
        add_steps = (reported == possible) & (possible == steps)
        count_in_unit = tax_unit.sum(own_minor) + adults + where(add_steps, steps, 0)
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
