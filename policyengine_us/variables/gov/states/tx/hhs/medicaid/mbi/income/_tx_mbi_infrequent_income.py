from policyengine_us.model_api import max_, min_, np


def tx_mbi_infrequent_exclusion(person, period, source, quarterly_cap):
    """Apply the SSI cap to receipts in chronological order within the quarter."""
    received = max_(person(source, period), 0)
    if not received.any():
        return received
    months_per_quarter = 3
    prior_months = (period.start.month - 1) % months_per_quarter
    prior = np.zeros_like(received)
    for i in range(1, prior_months + 1):
        prior = prior + max_(person(source, period.offset(-i)), 0)
    return min_(received, max_(quarterly_cap - prior, 0))
