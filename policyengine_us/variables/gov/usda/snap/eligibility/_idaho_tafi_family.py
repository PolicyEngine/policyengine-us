from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash._payment_decides import (
    _payment_decides,
)


def outside_paid_tafi_family(person, period, parameters):
    """Whether a calculated Idaho grant is paid and leaves the person out.

    IDAPA 16.03.04.178 asks for TAFI, AABD or SSI for every member. A home without a
    grant in the year keeps the ordinary rules. Entered TANF doesn't say whom it
    covers, so it counts for everybody, as in the other states.
    """
    idaho = person.household("state_code_str", period) == "ID"
    entries = {"tanf", "tanf_if_takes_up", "is_tanf_recipient_paid_or_withheld"}
    if not idaho.any() or _payment_decides(
        person, period.this_year, entries, parameters
    ):
        return np.zeros_like(idaho)
    paid = person.spm_unit("id_tafi", period) > 0
    left_out = paid & ~person("id_tafi_family_member", period)
    # The recipient status is yearly and counts in months without a grant, too. Then
    # somebody whom the grant of another month leaves out isn't covered either.
    unpaid = idaho & ~paid
    if unpaid.any():
        for month in period.this_year.get_subperiods(MONTH):
            left_out = left_out | (
                unpaid
                & (person.spm_unit("id_tafi", month) > 0)
                & ~person("id_tafi_family_member", month)
            )
    return (
        idaho
        & left_out
        & ~person.spm_unit("receives_tanf", period)
        & (person("id_aabd", period) <= 0)
    )
