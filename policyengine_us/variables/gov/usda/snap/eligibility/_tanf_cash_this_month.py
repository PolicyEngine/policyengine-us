from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash._payment_decides import (
    _payment_decides,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


def savings_by_person(person, period, parameters):
    """The savings that SNAP counts for each person, without the ones of SSI recipients."""
    sources = parameters(period).gov.usda.snap.asset_test.sources
    receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
    savings = add(person, period.this_year, sources).astype(float)
    return where(receives_ssi, 0, max_(savings, 0))


def snap_savings_limit(spm_unit, period, parameters):
    limit = parameters(period).gov.usda.snap.asset_test.limit
    aged_or_disabled = spm_unit("has_snap_elderly_disabled_member", period)
    return where(aged_or_disabled, limit.elderly_disabled, limit.standard)


def grant_is_known_by_month(spm_unit, period, parameters):
    """Whether TANF cash is Arkansas's calculated grant, which goes by month.

    Where the entries fit another TEA family too, or another caretaker would join, the
    grant can be wrong in some months, so its yearly amount and status count. They would
    carry the grant of somebody who qualifies only from March, under a new federal law,
    back to January. So the months count then, except in a home with two families.
    """
    arkansas = spm_unit.household("state_code_str", period) == "AR"
    if not arkansas.any():
        return arkansas
    yearly_entries = {"tanf", "tanf_if_takes_up", "is_tanf_recipient_paid_or_withheld"}
    if _payment_decides(spm_unit, period.this_year, yearly_entries, parameters):
        return np.zeros_like(arkansas)
    unclear = spm_unit("ar_tea_family_is_unclear", period) | spm_unit(
        "ar_tea_other_caretaker_would_join", period
    )
    if unclear.any():
        year = period.this_year
        months = year.get_subperiods(MONTH)
        person = spm_unit.members
        joins_later = spm_unit.any(
            person("ar_tea_immigration_status_eligible", months[0])
            != person("ar_tea_immigration_status_eligible", months[-1])
        )
        other_family = spm_unit("ar_tea_has_other_family", year)
        unclear = unclear & (other_family | ~joins_later)
    return arkansas & ~unclear


def tea_unit_is_known(spm_unit, period):
    """Whether an Arkansas SPM unit shows who receives its TEA grant.

    It needs a qualifying child and no second family. The TEA rules that the model has
    start in July 1997.
    """
    arkansas = spm_unit.household("state_code_str", period) == "AR"
    if not arkansas.any() or period.start < (1997, 7, 1):
        return np.zeros_like(arkansas)
    has_child = spm_unit.any(spm_unit.members("ar_tea_qualifying_child", period))
    other_family = spm_unit("ar_tea_has_other_family", period.this_year)
    return arkansas & has_child & ~other_family


def outside_idaho_tafi_family(person, period, parameters):
    """Whether a calculated Idaho TAFI grant leaves the person without cash.

    IDAPA 16.03.04.178 asks for TAFI, AABD or SSI for every member of the
    household. Entered TANF doesn't say whom it covers, so it counts for
    everybody, as in the other states.
    """
    idaho = person.household("state_code_str", period) == "ID"
    yearly_entries = {"tanf", "tanf_if_takes_up", "is_tanf_recipient_paid_or_withheld"}
    if not idaho.any() or _payment_decides(
        person, period.this_year, yearly_entries, parameters
    ):
        return np.zeros_like(idaho)
    return (
        idaho
        & ~person.spm_unit("receives_tanf", period)
        & ~person("id_tafi_family_member", period)
        & (person("id_aabd", period) <= 0)
    )


def left_out_as_student(person, period):
    """A student whom SNAP leaves out, with their savings (7 CFR 273.11(d)).

    The model takes a student with a return of their own beside a child under six for
    the child's caregiver, who can get SNAP. Without a child of their own nothing shows
    that, so they count as left out here.
    """
    year = period.this_year
    own_child = (person("own_children_in_household", year) > 0) | (
        linked_child_count(person, year) > 0
    )
    can_get_snap = person("meets_snap_non_parent_student_exception", period) | (
        person("meets_snap_parent_exception", period) & own_child
    )
    return person("is_snap_higher_ed_student", year) & ~can_get_snap


def tanf_cash_this_month(spm_unit, period, parameters):
    """Whether the unit receives TANF cash this month, by the yearly recipient status.

    The status is yearly, so a recipient counts in every month. Arkansas is the
    exception: its grant is calculated by month, and a family whose grant starts in
    March receives nothing in January. An amount entered for the year doesn't say
    which months it covers, so it counts in every month.
    """
    receives = spm_unit("is_tanf_recipient_paid_or_withheld", period.this_year)
    # An Arizona grant too small to be paid that only a child applied for covers no
    # adult. 7 CFR 273.2(j)(2)(i)(A) asks that "all members" get cash assistance.
    withheld = spm_unit("az_tanf_withheld_aid", period.this_year)
    status = {"is_tanf_recipient_paid_or_withheld"}
    if withheld.any() and not _payment_decides(
        spm_unit, period.this_year, status, parameters
    ):
        unpaid = withheld & (spm_unit("tanf", period.this_year) <= 0)
        child_only = spm_unit("az_tanf_child_only_application", period)
        receives = receives & ~(unpaid & child_only)
    by_month = grant_is_known_by_month(spm_unit, period, parameters)
    if not by_month.any():
        return receives
    return receives & (~by_month | (spm_unit("ar_tea", period) > 0))


def tanf_income_this_month(spm_unit, period, parameters):
    """The TANF cash that counts as SNAP income this month.

    7 CFR 273.10(c)(2)(i) counts income "only in the month it is expected to be
    received, unless the income is averaged". A calculated Arkansas grant counts in the
    months that have it. Other TANF is yearly, so each month has a twelfth.
    """
    twelfth = add(spm_unit, period, ["tanf"])
    by_month = grant_is_known_by_month(spm_unit, period, parameters)
    if not by_month.any():
        return twelfth
    return where(by_month & (twelfth > 0), spm_unit("ar_tea", period), twelfth)
