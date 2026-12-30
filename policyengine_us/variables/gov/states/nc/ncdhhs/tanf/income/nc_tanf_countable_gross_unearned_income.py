from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
)


class nc_tanf_countable_gross_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Carolina TANF countable gross unearned income"
    unit = USD
    definition_period = MONTH
    dtype = np.float64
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
        return support_budget(spm_unit, period, p)


def _cents(amount):
    # Recover whole cents only if they round-trip through the stored dtype.
    raw = amount.astype(np.float64) * 100
    cents = np.rint(raw)
    return where((cents / 100).astype(amount.dtype) == amount, cents, raw)


def monthly_income(person, period, sources, override, separate):
    """WF-114 VII. Spread annual amounts unless monthly pay is supplied.

    A TANF gross schedule replaces the common sources only. Report NC-only
    sources separately and leave child support to the routing test below.
    """
    annual = np.zeros(person.count, dtype=np.float64)
    extra = np.zeros_like(annual)
    for source in sources:
        if source == "nc_tanf_countable_railroad_benefits":
            # The student and parent tests can change during the year.
            extra += person(source, period) * MONTHS_IN_YEAR * 100
            continue
        cents = _cents(person(source, period.this_year))
        if source in separate:
            extra += cents
        else:
            annual += cents
    # Input presence covers the whole array. Reconcile each person's pay,
    # excluding farm and other NC-only sources, before treating blanks as
    # zero. Otherwise a second family's entry can erase a month's pay.
    reported = np.zeros_like(annual)
    current = np.zeros_like(annual)
    for month in period.this_year.get_subperiods(MONTH):
        if has_input_for_period(person.simulation, override, month):
            amount = _cents(person(override, month))
            reported += amount
            if month == period:
                current = amount
    matched = (annual == 0) | (np.rint(reported) == np.rint(annual))
    common = where(matched, current, annual / MONTHS_IN_YEAR)
    return (common + extra / MONTHS_IN_YEAR) / 100


def support_budget(spm_unit, period, p):
    person = spm_unit.members
    # State Plan Financial Rules 3 and 4: no income of SSI recipients
    # is counted.
    is_ssi_recipient = person("nc_tanf_ssi_recipient", period)
    is_child = person("nc_tanf_qualifying_child", period)
    excluded = is_ssi_recipient
    # 10A NCAC 71W .0408(a), WF-114 and rule 4 of the 2016 state plan count
    # excluded parents' income but only the income of children included in
    # the assistance unit. The date is the one from which the size leaves
    # out members without a qualifying status.
    if period.this_year.start >= (2017, 2, 1):
        qualified = person("nc_tanf_immigration_status_eligible", period)
        excluded = excluded | (is_child & ~qualified)
    # WF-114 section I counts no income of a non-parent adult caretaker or
    # of that person's spouse.
    excluded = (
        excluded
        | person("nc_tanf_excluded_non_parent_adult", period)
        | person("nc_tanf_non_parent_caretaker", period)
    )
    gross_unearned = monthly_income(
        person,
        period,
        p.income.unearned,
        "tanf_gross_unearned_income",
        ("workers_compensation",),
    )
    countable_unearned = spm_unit.sum(where(excluded, 0, gross_unearned))
    # WF-114 section XII: child support is unearned income of the
    # dependent child. Support reported by an excluded parent or other
    # adult for an included child still counts.
    child_support = _cents(person("child_support_received", period.this_year)) / (
        100 * MONTHS_IN_YEAR
    )
    # Without an adult, support reported by an identified minor parent
    # is for the child. Keep the parent's own income excluded.
    minor_parent = ~person.spm_unit.any(~is_child) & is_parent_of_child_in_spm_unit(
        person, period.this_year, is_child
    )
    support = where(excluded & is_child & ~minor_parent, 0, child_support)
    countable_child_support = spm_unit.sum(support)
    # .0408(e)(3) leaves out support that is routed through the state, so it
    # counts only for the months in which the unit isn't enrolled.
    enrolled = spm_unit("is_tanf_enrolled", period)
    return countable_unearned + where(enrolled, 0, countable_child_support)
