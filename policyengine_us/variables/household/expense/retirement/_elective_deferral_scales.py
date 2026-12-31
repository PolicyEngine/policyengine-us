from typing import NamedTuple

import numpy as np

from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.retirement._ira_supplied_contributions import (
    supplied_amount,
)


def reaches_regular_limit(traditional, roth, regular_limit):
    """Whether 403(b) deferrals, each in whole cents, reach the regular limit."""
    cents = np.rint(traditional.astype(np.float64) * 100)
    cents = cents + np.rint(roth.astype(np.float64) * 100)
    return cents >= np.rint(regular_limit * 100)


def _room_per_dollar(room, amount):
    """The share of an amount that the room covers, also below one dollar."""
    asked = amount > 0
    return where(asked, room / where(asked, amount, 1), 1)


def contribution_parts(person, period, name):
    """Separate fixed payments from outstanding requests, person by person."""
    desired = max_(person(name + "_desired", period), 0).astype(np.float64)
    actual = supplied_amount(person, name, period)
    if actual is None:
        return np.zeros_like(desired), desired
    fixed = max_(actual, 0).astype(np.float64)
    return fixed, where(fixed > 0, 0, desired)


def _plan_scales(a, b, room, room_a, room_b, ceiling=1):
    """Split proportionally, releasing a binding plan's excess to the other."""
    cap_a = min_(ceiling, _room_per_dollar(max_(room_a, 0), a))
    cap_b = min_(ceiling, _room_per_dollar(max_(room_b, 0), b))
    common = _room_per_dollar(max_(room, 0), a + b)
    return (
        min_(cap_a, max_(common, _room_per_dollar(room - b * cap_b, a))),
        min_(cap_b, max_(common, _room_per_dollar(room - a * cap_a, b))),
    )


class DeferralAllocation(NamedTuple):
    shared: np.ndarray
    pretax: np.ndarray
    roth: np.ndarray
    traditional_401k: np.ndarray
    traditional_403b: np.ndarray
    roth_401k: np.ndarray
    roth_403b: np.ndarray


def elective_deferral_scales(person, period, parameters, allowance):
    """Return common scales and the amounts after plan-specific limits."""
    ft401, t401 = contribution_parts(person, period, "traditional_401k_contributions")
    ft403, t403 = contribution_parts(person, period, "traditional_403b_contributions")
    fr401 = fr403 = r401 = r403 = np.zeros_like(t401)
    if period.start.year >= 2006:
        # P.L. 107-16 §617(f) starts designated Roth deferrals in 2006.
        fr401, r401 = contribution_parts(person, period, "roth_401k_contributions")
        fr403, r403 = contribution_parts(person, period, "roth_403b_contributions")

    p = parameters(period).gov.irs.gross_income.retirement_contributions
    regular = getattr(p.limit, "401k")
    statutory = person("elective_deferral_limit", period).astype(np.float64)
    # Evaluate the ordinary bracket just below the enhanced age range.
    schedule = p.catch_up.limit.k401
    ordinary = regular + schedule.calc(min_(person("age", period), 59))
    limit401 = where(
        person("k401_standard_catch_up_only", period),
        min_(ordinary, statutory),
        statutory,
    )
    limit403 = where(
        person("k403b_standard_catch_up_only", period),
        min_(ordinary, statutory),
        statutory,
    )

    # An unrelated plan uses section 402(g) room, but does not reduce
    # the employer's pretax ceiling under 26 CFR 1.414(v)-2(b)(1).
    reported = max_(person("self_employed_pension_elective_deferrals", period), 0)
    fixed401 = ft401 + fr401
    fixed403 = ft403 + fr403
    available = max_(statutory - reported, 0)
    room = available + allowance - fixed401 - fixed403
    room401 = min_(available, limit401) - fixed401
    room403 = limit403 + allowance - fixed403
    override = supplied_amount(person, "elective_deferral_contribution_scale", period)
    s401, s403 = _plan_scales(
        t401 + r401,
        t403 + r403,
        room,
        room401,
        room403,
        1 if override is None else override,
    )
    shared = min_(s401, s403)

    # Both coverage flags are false before the Roth requirement starts.
    covered_401 = person("k401_roth_catch_up_required", period)
    covered_403 = person("k403b_roth_catch_up_required", period)
    capped_401 = where(covered_401, t401, 0)
    capped_403 = where(covered_403, t403, 0)
    fixed_pretax = where(covered_401, ft401, 0) + where(covered_403, ft403, 0)
    pretax_room = regular + where(covered_403, allowance, 0) - fixed_pretax
    override = supplied_amount(
        person, "traditional_elective_deferral_contribution_scale", period
    )
    p401, p403 = _plan_scales(
        capped_401,
        capped_403,
        pretax_room,
        regular - ft401,
        pretax_room,
        1 if override is None else override,
    )
    scale401 = where(covered_401, min_(s401, p401), s401)
    scale403 = where(covered_403, min_(s403, p403), s403)
    traditional_401 = t401 * scale401
    traditional_403 = t403 * scale403
    pretax = min_(shared, min_(p401, p403))

    # Only a pretax cut releases additional room for requested Roth dollars.
    restore = ((capped_401 > 0) & (p401 < s401)) | ((capped_403 > 0) & (p403 < s403))
    override = supplied_amount(
        person, "roth_elective_deferral_contribution_scale", period
    )
    a, b = _plan_scales(
        r401,
        r403,
        room - traditional_401 - traditional_403,
        room401 - traditional_401,
        room403 - traditional_403,
        1 if override is None else override,
    )
    roth401 = where(restore, a, s401) if override is None else a
    roth403 = where(restore, b, s403) if override is None else b
    return DeferralAllocation(
        shared,
        pretax,
        min_(roth401, roth403),
        # Match the public scale variables' precision at payout only.
        t401 * scale401.astype(np.float32),
        t403 * scale403.astype(np.float32),
        r401 * roth401.astype(np.float32),
        r403 * roth403.astype(np.float32),
    )
