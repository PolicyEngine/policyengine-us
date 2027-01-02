from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_dependent_allowance import (
    both_start_days_entered,
    filers,
    parent_id_links,
)
from policyengine_us.variables.gov.states.me.dol.unemployment_insurance.me_ui_benefits_already_paid import (
    benefits_left,
)
from policyengine_us.variables.gov.states.me.dol.unemployment_insurance.me_ui_weekly_benefit_amount import (
    claim_rate,
)
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    benefit_year_start_dates,
)


class me_ui_child_meets_incapacity_conditions(Variable):
    documentation = """
    Enter true for this child only when the child is incapable of earning a
    living and meets the support conditions of 39-A M.R.S. § 102(8)(C) as
    incorporated by 26 M.R.S. § 1191(6) for the claim year. School attendance
    is unnecessary. Disability alone does not establish these conditions.
    False means no additional evidence for this year.
    """
    value_type = bool
    entity = Person
    label = "Child meets Maine UI incapacity and support conditions"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.ME
    reference = (
        "https://www.legislature.maine.gov/statutes/26/title26sec1191.html",
        "https://www.legislature.maine.gov/statutes/39-A/title39-Asec102.html",
    )

    def calculate_output(simulation, variable_name, period):
        # Core skips carry-forward for inputs with an output hook.
        return simulation.calculate(variable_name, period)


class me_ui_dependent_allowance(Variable):
    documentation = """
    26 M.R.S. § 1191(6) pays the allowance for an "unemancipated child of the
    individual". Rules 12-172, ch. 8, § 1(A) counts a natural-born child, an
    adopted child and a stepchild, the child of the claimant's spouse. A tax
    dependent doesn't count when the parent ids show that neither the head nor
    the spouse is a parent, such as a grandchild, a brother or sister, a niece
    or a nephew. A dependent without that information counts. On a separate
    return the spouse is the other filer in the claimant's marital unit,
    even if children share it. A two-person unit also identifies the spouse. If
    the only parent id names another dependent, such as the claimant's partner,
    the other parent is unknown. The child then counts, unless that dependent's
    own ids make them a child, brother or sister of a filer. The law also
    counts a child in the claimant's custody while a petition to adopt the
    child is pending: give that child the claimant's id as a parent. If the
    filing day of a filer's claim keeps the result of January 1 (see
    me_ui_weekly_benefit_amount), every dependent below the age limits counts
    here. If the allowance then passes from the head to the spouse, me_ui leaves out
    a child who is shown to be somebody else's.

    The allowance rose from $10 to $25 a child, and its cap from 50 to 75
    percent of the weekly benefit amount, on October 18, 2021 (P.L. 2021,
    c. 456, § 16). A claim's weeks run from
    unemployment_insurance_benefit_year_start_day, or from January 1 if that
    is blank or in an earlier year. A 2021 claim that ends before October 18
    gets the earlier terms, and one that starts from then on the later terms.
    A claim from after that day needs its start day, or it gets the earlier
    terms: at most $135 a year too little for each child, and at most $225 for
    the spouse's weeks in which the head isn't paid.
    No source we found says which terms apply to a claim open on that day. In
    2021 the model gives it, and the claim of the other filer, the later terms,
    and then passes no allowance from the head to the spouse. In 2022 the
    allowance passes to the spouse as for any other claim.

    Not modeled: until October 18, 2021, a child counted only for a claimant
    who "wholly or mainly" supported the child. No input shows that person
    (issue 13317). So under the earlier terms no allowance passes from the head
    to the spouse: a spouse who was due it gets at most $260 a year too little
    for each child on a claim paid in full, and $510 with partial payments all
    year. Also not modeled: until that day no allowance was due for a week in
    which the claimant's spouse was employed full time and helped support the
    children.
    """
    value_type = float
    entity = Person
    label = "Maine UI weekly dependent allowance"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ME
    reference = (
        "https://www.legislature.maine.gov/statutes/26/title26sec1191.html",
        "https://www.legislature.maine.gov/statutes/26/title26sec1043.html",
        "https://www.legislature.maine.gov/statutes/39-A/title39-Asec102.html",
        "https://lldc.mainelegislature.org/Open/Laws/1989/1989_PL_c363.pdf#page=4",
        "https://lldc.mainelegislature.org/Open/Laws/2021/2021_PL_c456.pdf#page=7",
        "https://www.maine.gov/sos/sites/maine.gov.sos/files/inline-files/172c008-2024-045%20%28AMD%29.doc",
    )

    def formula(person, period, parameters):
        tax_unit = person.tax_unit
        claiming = claims_benefits(person, period, parameters)
        # Only one parent may claim a child for a week. The head gets the
        # allowance when claiming; otherwise a claiming spouse does. When both
        # claim, the rule picks the parent who filed first, which the model
        # cannot see, so the head gets it.
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        head_claiming = tax_unit.any(head & claiming)
        claimant = where(head_claiming, head, spouse & claiming)
        return where(
            claimant,
            child_allowance(person, period, parameters),
            0,
        )


def claims_benefits(person, period, parameters):
    """Whether each person is paid for at least one week.

    A parent claims benefits when monetarily eligible, unemployed past the
    waiting week, and earning less than the WBA plus the excess earnings cap,
    with a balance left on the claim.
    The test reads inputs, not me_ui_weekly_payable, which depends on the
    allowance.
    """
    return claims_weeks(person, period, parameters) & (
        benefits_left(person, period) > 0
    )


def claims_weeks(person, period, parameters):
    """Whether each person would be paid for at least one week if a balance is left."""
    p = parameters(period).gov.states.me.dol.unemployment_insurance
    wba = person("me_ui_weekly_benefit_amount", period)
    eligible = person("me_ui_monetarily_eligible", period)
    weeks = person("weeks_unemployed", period)
    earnings = person("me_ui_gross_weekly_earnings", period)
    return (
        eligible
        & (weeks > p.waiting_weeks)
        & (earnings < wba + p.partial.excess_earnings_cap)
    )


def allowance_change_date(person, period):
    """Return the day in the period on which the amount changes, or None."""
    tree = person.simulation.tax_benefit_system.parameters
    amount = tree.get_child(
        "gov.states.me.dol.unemployment_insurance.dependents.amount"
    )
    for value in amount.values_list:
        if str(period.start) < value.instant_str <= str(period.stop):
            return value.instant_str
    return None


def claims_and_change(person, period, parameters, change):
    """Return whether each claim ends before the amount changes, and whether
    the law's terms for the tax unit's claims are unsettled.
    """
    day = np.datetime64(change, "D")
    days = person("unemployment_insurance_benefit_year_start_day", period)
    start = benefit_year_start_dates(days, period)
    length = np.ceil(max_(person("weeks_unemployed", period), 0) * 7)
    before = start + length.astype(int).astype("timedelta64[D]") <= day
    after = start >= day
    tax_unit = person.tax_unit
    claimant = filers(person, period) & claims_benefits(person, period, parameters)
    # One filer's claim ends before the change and the other's starts after
    # it. Without both start days, the weeks they share are unknown.
    apart = tax_unit.any(claimant & before) & tax_unit.any(claimant & after)
    unsettled = tax_unit.any(claimant & ~before & ~after) | (
        apart & ~both_start_days_entered(person, period)
    )
    return before, unsettled


def allowance_passes_to_spouse(person, period, parameters):
    """Return whether the allowance can pass from the head to each person for
    weeks in which only that person is paid.

    It can't for a claim under terms that ask for the child's main support,
    whom no input shows, or if the terms of the tax unit's claims are unsettled.
    """
    p = parameters(period).gov.states.me.dol.unemployment_insurance.dependents
    change = allowance_change_date(person, period)
    if change is None:
        return np.full(person.count, not p.main_support_required)
    before, unsettled = claims_and_change(person, period, parameters, change)
    later = parameters(change).gov.states.me.dol.unemployment_insurance.dependents
    required = where(before, p.main_support_required, later.main_support_required)
    return ~required & ~unsettled


def child_allowance(person, period, parameters, january_count=True):
    """Return the weekly allowance for the children who count.

    If the filing day of a filer's claim keeps the result of January 1, every
    dependent below the age limits counts, unless ``january_count`` is false.
    """
    tax_unit = person.tax_unit
    wba = person("me_ui_weekly_benefit_amount", period)
    age = person("age", period)
    dependent = person("is_tax_unit_dependent", period)
    student = person("is_full_time_student", period)
    p = parameters(period).gov.states.me.dol.unemployment_insurance.dependents
    age_eligible = (age < p.child_age_limit) | (student & (age < p.student_age_limit))
    _, names_others = parent_id_links(
        person, period, count_open_links=True, include_larger_units=True
    )
    _, keeps_january = claim_rate(person, period, parameters)
    # Keep the January exception for age and study only. Incapacity cannot
    # establish a relationship when the child names other parents.
    incapacity = person("me_ui_child_meets_incapacity_conditions", period)
    counts = dependent & (age_eligible | (incapacity & ~names_others))
    count = where(
        keeps_january & january_count,
        tax_unit.sum(counts),
        tax_unit.sum(counts & ~names_others),
    )

    def allowance(p):
        return min_(count * p.amount, wba * p.wba_cap)

    change = allowance_change_date(person, period)
    if change is None:
        return allowance(p)
    before, unsettled = claims_and_change(person, period, parameters, change)
    later = parameters(change).gov.states.me.dol.unemployment_insurance.dependents
    return where(before & ~unsettled, allowance(p), allowance(later))
