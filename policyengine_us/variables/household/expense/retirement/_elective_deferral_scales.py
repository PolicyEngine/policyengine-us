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


def elective_deferral_scales(
    person, period, parameters, allowance, *, use_actual=False
):
    """Calculate the shared, pretax and Roth scales."""
    t401 = max_(person("traditional_401k_contributions_desired", period), 0)
    t403 = max_(person("traditional_403b_contributions_desired", period), 0)
    r401 = np.zeros_like(t401)
    r403 = np.zeros_like(t403)
    if period.start.year >= 2006:
        # P.L. 107-16 §617(f) starts designated Roth deferrals in 2006.
        r401 = max_(person("roth_401k_contributions_desired", period), 0)
        r403 = max_(person("roth_403b_contributions_desired", period), 0)
    limit = person("elective_deferral_limit", period)
    # Deferrals to the person's own self-employed plan use the same yearly limit.
    reported = max_(person("self_employed_pension_elective_deferrals", period), 0)
    limit = max_(limit - reported, 0)
    shared = supplied_amount(person, "elective_deferral_contribution_scale", period)
    if shared is None:
        # Only 403(b) deferrals can use the long-service increase.
        combined = _room_per_dollar(limit + allowance, (t401 + r401) + (t403 + r403))
        shared = min_(min_(combined, _room_per_dollar(limit, t401 + r401)), 1)

    # Both coverage flags are false before the Roth requirement starts.
    covered_401 = person("k401_roth_catch_up_required", period)
    covered_403 = person("k403b_roth_catch_up_required", period)
    capped_401 = where(covered_401, t401, 0)
    capped_403 = where(covered_403, t403, 0)
    p = parameters(period).gov.irs.gross_income.retirement_contributions
    regular = max_(getattr(p.limit, "401k") - reported, 0)
    pretax_limit = regular + where(covered_403, allowance, 0)
    pretax = min_(
        shared,
        min_(
            _room_per_dollar(pretax_limit, capped_401 + capped_403),
            _room_per_dollar(regular, capped_401),
        ),
    )

    # The shared and pretax scales can't read the final amounts, which depend on them.
    # The final Roth calculation respects supplied actual contributions.
    if use_actual:
        pretax = person("traditional_elective_deferral_contribution_scale", period)
        traditional_401 = person("traditional_401k_contributions", period)
        traditional_403 = person("traditional_403b_contributions", period)
    else:
        traditional_401 = t401 * where(covered_401, pretax, shared)
        traditional_403 = t403 * where(covered_403, pretax, shared)

    room = max_(limit + allowance - traditional_401 - traditional_403, 0)
    room_401 = max_(limit - traditional_401, 0)
    desired = r401 + r403
    roth_scale = room / where(desired > 0, desired, 1)
    roth_401_scale = where(r401 > 0, room_401 / where(r401 > 0, r401, 1), 1)
    restored = min_(min_(roth_scale, roth_401_scale), 1)
    roth = where(pretax < shared, restored, shared)
    return shared, pretax, roth
