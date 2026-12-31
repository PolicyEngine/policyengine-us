from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash._payment_decides import (
    _payment_decides,
)

# Each of these states works out its grant for its own list of members.
TANF_CASE_MEMBER = {
    "MO": "mo_tanf_is_assistance_unit_member",
    "MS": "ms_tanf_is_assistance_unit_member",
    "SD": "sd_tanf_is_assistance_unit_member",
}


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


def tanf_cash_this_month(spm_unit, period, parameters):
    """Whether the unit receives TANF cash this month, by the yearly recipient status.

    The status is yearly, so a recipient generally counts in every month.
    Arkansas calculates its grant by month, so a family whose grant starts in
    March receives nothing in January. Pennsylvania also uses monthly eligibility
    where SNAP counts monthly wages. An amount entered for the year doesn't say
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
    pennsylvania = spm_unit.household("state_code_str", period) == "PA"
    if pennsylvania.any():
        # Where SNAP counts the pay in its months, the receipt goes by month too.
        # A grant under $10 isn't paid, but the family stays a recipient.
        monthly = pennsylvania & spm_unit("snap_counts_pay_by_month", period.this_year)
        receives = receives & (~monthly | spm_unit("pa_tanf_eligible", period))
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
