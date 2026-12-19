"""Monthly evidence for Montana LIHEAP manual section 3.11."""

from policyengine_us.model_api import MONTHS_IN_YEAR, clip, np


def application_months(spm_unit, period):
    """Yield the households applying in each month and their application period."""
    months = clip(spm_unit("mt_liheap_application_month", period), 1, MONTHS_IN_YEAR)
    for month in np.unique(months):
        yield months == month, period.first_month.offset(int(month) - 1)


def receives_tanf(spm_unit, month, parameters):
    # The national TANF total is annual. Apply its take-up and reform rules
    # to the Montana payment for the reference month only.
    return (
        (spm_unit("mt_tanf", month) > 0)
        & spm_unit("takes_up_tanf_if_eligible", month.this_year)
        & (not parameters(month).gov.hhs.tanf.abolish_tanf)
    )
