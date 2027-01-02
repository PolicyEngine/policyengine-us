from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
)


class nc_tanf_countable_gross_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Carolina TANF countable gross unearned income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NC
    reference = (
        "https://www.ncdhhs.gov/efs-wf-06-2025a2/open#page=18",
        # PDF pages 2, 45
        "https://policies.ncdhhs.gov/wp-content/uploads/wf-114_1-2-2024.pdf#page=2",
        # PDF page 34, financial rule 4
        "https://www.ncdhhs.gov/documents/files/dss/dcdl/economicservices/efs-wf-29-2015a/download#page=34",
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2071%20-%20adult%20and%20family%20support/subchapter%20w/subchapter%20w%20rules.pdf#page=7",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.tanf
        income, _, _ = support_budget(spm_unit, period, p)
        return income


def _cents(amount):
    # Recover whole cents only if they round-trip through the stored dtype.
    raw = amount.astype(np.float64) * 100
    cents = np.rint(raw)
    return where((cents / 100).astype(amount.dtype) == amount, cents, raw)


def _income_cents(person, period, sources):
    total = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        total += _cents(person(source, period))
    return total


def support_budget(spm_unit, period, p):
    person = spm_unit.members
    # State Plan Financial Rules 3 and 4: no income of SSI recipients
    # is counted.
    is_ssi_recipient = person("nc_tanf_ssi_recipient", period)
    is_child = person("age", period) < p.eligibility.age_limit
    excluded = is_ssi_recipient
    # 10A NCAC 71W .0408(a), WF-114 and rule 4 of the 2016 state plan count
    # excluded parents' income but only the income of children included in
    # the assistance unit. The date is the one from which the size leaves
    # out members without a qualifying status.
    if period.start >= (2017, 2, 1):
        qualified = person("nc_tanf_immigration_status_eligible", period)
        excluded = excluded | (is_child & ~qualified)
    # WF-114 section I counts no income of a non-parent adult caretaker or
    # of that person's spouse.
    excluded = (
        excluded
        | person("nc_tanf_excluded_non_parent_adult", period)
        | person("nc_tanf_non_parent_caretaker", period)
    )
    gross_unearned = add(person, period, p.income.unearned)
    countable_unearned = spm_unit.sum(where(excluded, 0, gross_unearned))
    # WF-114 section XII: child support is unearned income of the
    # dependent child. Support reported by an excluded parent or other
    # adult for an included child still counts.
    child_support = person("child_support_received", period)
    # Without an adult, support reported by an identified minor parent
    # is for the child. Keep the parent's own income excluded.
    minor_parent = ~person.spm_unit.any(~is_child) & is_parent_of_child_in_spm_unit(
        person, period, is_child
    )
    support = where(excluded & is_child & ~minor_parent, 0, child_support)
    countable_child_support = spm_unit.sum(support)
    # .0408(e)(3) leaves out support that is routed through the state, so it
    # counts only for the months in which the unit isn't enrolled.
    enrolled_months = np.zeros(spm_unit.count)
    for month in period.get_subperiods(MONTH):
        enrolled_months = enrolled_months + spm_unit("is_tanf_enrolled", month)
    # Limit the loss to the payment for unenrolled months. If support
    # leaves less than the minimum payment, those months pay nothing.
    need = spm_unit("nc_tanf_need_standard", period)
    earned = spm_unit("nc_tanf_countable_earned_income", period)
    remaining = max_(need - earned - countable_unearned, 0)
    rate = p.benefit.payment_percentage
    minimum = p.eligibility.average_reduced_need_standard_threshold
    # Financial Rules 6 and 8 of the October 2016 and 2019 plans.
    # Start with the first full calendar year of the earlier plan.
    if period.start >= (2017, 1, 1):
        # Compare before rounding the grant. Rule 6 disregards a share of
        # net earnings, including losses, after the person exclusions.
        counted = ~(is_child | person("nc_tanf_pupil_of_18", period) | excluded)
        net_share = 1 - p.income.earned_income_exclusion_rate
        gross = add(person, period, p.income.earned)
        normal = spm_unit.sum(where(counted, gross, 0)) * net_share
        # Compare each unit at the stored precision. A different total,
        # including zero, is already net of the earnings exclusion.
        wages = _income_cents(person, period, p.income.earned)
        earned_cents = where(
            earned != normal.astype(earned.dtype),
            _cents(earned),
            spm_unit.sum(where(counted, wages, 0)) * net_share,
        )
        other = _income_cents(person, period, p.income.unearned)
        other_cents = spm_unit.sum(where(excluded, 0, other))
        balance = need.astype(np.float64) * 100 - other_cents - earned_cents
        before_support = max_(balance, 0) * rate / (100 * MONTHS_IN_YEAR)
        after_support = (
            (max_(balance, 0) - spm_unit.sum(_cents(support)))
            * rate
            / (100 * MONTHS_IN_YEAR)
        )
        below_minimum = after_support < minimum
    else:
        before_support = remaining * rate / MONTHS_IN_YEAR
        payment = (remaining - countable_child_support) * rate
        below_minimum = payment < minimum * MONTHS_IN_YEAR
    capped = (enrolled_months > 0) & (countable_child_support > 0) & below_minimum
    share = (MONTHS_IN_YEAR - enrolled_months) / MONTHS_IN_YEAR
    income = (
        countable_unearned + where(capped, remaining, countable_child_support) * share
    )
    return income, capped, before_support
