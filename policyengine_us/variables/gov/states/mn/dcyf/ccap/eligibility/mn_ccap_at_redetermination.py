from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


class mn_ccap_at_redetermination(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "At Minnesota CCAP redetermination"
    documentation = (
        "Report a redetermination in the month it occurs. This starts a new "
        "eligibility period even when the date differs from the anniversary "
        "in the reported enrollment history."
    )
    defined_for = StateCode.MN
    reference = "https://www.revisor.mn.gov/statutes/cite/142E.03#stat.142E.03.3"


def certification_history(spm_unit, period):
    """Return prior months in the current certification and renewal status."""
    active = np.ones(spm_unit.count, dtype=bool)
    months = np.zeros(spm_unit.count, dtype=int)
    reported_renewal = np.zeros(spm_unit.count, dtype=bool)
    current = period
    while period.start.year >= FIRST_MODELED_YEAR:
        reported = has_input_for_period(spm_unit.simulation, "mn_ccap_enrolled", period)
        if not reported and period != current:
            break
        active &= spm_unit("mn_ccap_enrolled", period)
        months += active
        # Include the renewal month itself, then stop looking back for
        # that family. A carried-forward flag is not another renewal.
        if has_input_for_period(
            spm_unit.simulation, "mn_ccap_at_redetermination", period
        ):
            renewed = active & spm_unit("mn_ccap_at_redetermination", period)
            if period == current:
                reported_renewal = renewed
            active &= ~renewed
        if not reported or not active.any():
            break
        period = period.offset(-1)
    prior_months = max_(months - 1, 0) % MONTHS_IN_YEAR
    anniversary = (months > 1) & (prior_months == 0)
    return prior_months, reported_renewal | anniversary
