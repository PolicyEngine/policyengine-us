from policyengine_us.model_api import MONTH, np


def income_share(person, period):
    """Share of a member's income counted under MPP 44-133.21."""
    member = person("ca_tanf_is_assistance_unit_member", period.this_year)
    # CAPI affects income only, unlike SSI/SSP (MPP 82-832.1(d)).
    if period.unit == MONTH:
        return member & (person("ca_capi_person", period) <= 0)
    # Annual sources are spread evenly across the months of the year.
    months = period.get_subperiods(MONTH)
    return member * np.mean(
        [person("ca_capi_person", month) <= 0 for month in months], axis=0
    )
