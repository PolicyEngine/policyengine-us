from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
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


def grant_follows_monthly_pay(spm_unit, year, parameters):
    """Use the TANF pay decision directly, without asking SNAP about pay."""
    person = spm_unit.members
    monthly = person("tanf_counts_pay_by_month", year)
    if not monthly.any():
        return np.zeros(spm_unit.count, dtype=bool)
    paid = (person("employment_income", year) > 0) | (
        person("total_unemployment_compensation", year) > 0
    )
    follows = spm_unit.any(monthly & paid)
    if _payment_decides(spm_unit, year, {"tanf", "tanf_if_takes_up"}, parameters):
        return np.zeros_like(follows)
    return follows


def grant_for_month(spm_unit, period):
    """Monthly state payments after the family's take-up decision."""
    grants = add(spm_unit, period, ["nj_wfnj", "nm_works", "oh_owf", "ny_tanf"])
    return grants * spm_unit("takes_up_tanf_if_eligible", period.this_year)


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
    # 7 CFR 273.2(j)(2)(i)(A) asks that "all members" get cash assistance.
    # A child-only Arizona grant covers no adult, even when paid.
    year = period.this_year
    arizona = spm_unit.household("state_code", period) == StateCode.AZ
    withheld = spm_unit("az_tanf_withheld_aid", period.this_year)
    status = {"is_tanf_recipient_paid_or_withheld"}
    if arizona.any() and not _payment_decides(spm_unit, year, status, parameters):
        child_only = arizona & spm_unit("az_tanf_child_only_application", period)
        if child_only.any():
            paid = spm_unit("tanf", year) > 0
            receives = receives & ~(withheld & ~paid & child_only)
            if not _payment_decides(
                spm_unit, year, {"tanf", "tanf_if_takes_up"}, parameters
            ):
                # 7 CFR 273.2(j)(2)(i)(E) counts SSI too, and (ix) leaves out people
                # who can't be SNAP members.
                person = spm_unit.members
                outside = ~(
                    person("az_tanf_child_only_payment_member", period)
                    | (person("ssi", period) > 0)
                    | person("receives_ssi", period)
                    | person("is_snap_excluded_member", period)
                )
                if has_input_for_period(spm_unit.simulation, "tanf_person", year):
                    outside &= person("tanf_person", year) <= 0
                receives = receives & ~(paid & child_only & spm_unit.any(outside))
    pennsylvania = spm_unit.household("state_code_str", period) == "PA"
    if pennsylvania.any():
        # Where SNAP counts the pay in its months, the receipt goes by month too.
        # A grant under $10 isn't paid, but the family stays a recipient.
        monthly = pennsylvania & spm_unit("snap_counts_pay_by_month", period.this_year)
        receives = receives & (~monthly | spm_unit("pa_tanf_eligible", period))
    monthly = grant_follows_monthly_pay(spm_unit, year, parameters)
    if monthly.any() and not _payment_decides(spm_unit, year, status, parameters):
        recipient = grant_for_month(spm_unit, period) > 0
        # Ohio keeps a recipient whose payment is withheld under the minimum.
        ohio = spm_unit.household("state_code", period) == StateCode.OH
        if ohio.any() and not has_input_for_period(
            spm_unit.simulation, "oh_owf", period
        ):
            recipient |= (
                ohio
                & spm_unit("oh_owf_grant_withheld", period)
                & spm_unit("takes_up_tanf_if_eligible", year)
            )
        receives = receives & (~monthly | recipient)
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
