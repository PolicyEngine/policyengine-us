from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_eligible_apart_from_means,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_parental_deeming_child import (
    _ssi_parental_deeming_child,
)


def _aged_18_in_an_earlier_month(person, period):
    """Whether this person was 18 or older in an earlier month of the year.

    age_in_month takes the person's entry for the month, or else the age of
    the year. So a person without monthly entries keeps the yearly answer.
    """
    earlier = np.zeros(person.count, dtype=bool)
    month = period.last_month
    while month.start.year == period.start.year:
        earlier |= person("age_in_month", month) >= 18
        month = month.last_month
    return earlier


class is_ssi_resource_deeming_child(Variable):
    value_type = bool
    entity = Person
    label = "Child subject to parental SSI resource deeming"
    definition_period = MONTH
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXVI-partA-sec1382c.htm",
        "https://www.ecfr.gov/current/title-20/section-416.1202#p-416.1202(b)",
        "https://www.ecfr.gov/current/title-20/section-416.1856",
        "https://www.ecfr.gov/current/title-20/section-416.1165",
        "https://www.ecfr.gov/current/title-20/section-416.1167",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320500",
        "https://secure.ssa.gov/poms.nsf/lnx/0501330200",
    )

    def formula(person, period, parameters):
        # SI 01330.200 B divides only among SSI-eligible children. Match
        # is_ssi_eligible's immigration gate without reading eligibility or
        # the resource test, which depend on this allocation.
        deeming_child = (
            _ssi_eligible_apart_from_means(person, period)
            & _ssi_parental_deeming_child(person, period)
            & ~person("ssi_lives_in_medical_treatment_facility", period)
            & ~person("ssi_resource_deeming_waiver", period)
            & ~person("ssi_resource_deeming_child_is_ineligible", period)
        )
        if not np.any(deeming_child):
            return deeming_child
        # 416.1202(b)(1) deems to a child under 18, and 416.1165 through the
        # month in which the child reaches 18.
        return deeming_child & ~_aged_18_in_an_earlier_month(person, period)
