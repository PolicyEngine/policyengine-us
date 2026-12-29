"""SSI figures a state supplement reads for a child on the combined-coverage rate.

SSA pays a child who is limited to $30 only because of private insurance the
state supplement "that would apply to them if they were not subject to the
$30 payment limit" (POMS SI 00520.011 C.6 and F.4).
"""

from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import temporary_override_branch

COMBINED_COVERAGE = "ssi_medical_facility_rate_due_to_combined_coverage"


def before_combined_limit(person, period, name):
    """A monthly SSI variable as it would be without the $30 limit.

    A branch without the limit gives these children's values, so their rate,
    in-kind support and parents' income all follow the usual rules. Everyone
    else keeps their own value.
    """
    value = person(name, period)
    combined = person(COMBINED_COVERAGE, period)
    if not combined.any():
        return value
    # The branch is removed after use, so a later input change is never missed.
    with temporary_override_branch(
        person.simulation,
        f"ssi_before_combined_limit_{period}",
        period,
        {COMBINED_COVERAGE: np.zeros(person.count, dtype=bool)},
    ) as branch:
        return where(combined, branch.person(name, period), value)
