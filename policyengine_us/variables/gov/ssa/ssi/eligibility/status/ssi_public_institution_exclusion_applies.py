from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    _entered_status,
)


class ssi_public_institution_exclusion_applies(Variable):
    value_type = bool
    entity = Person
    label = "Public institution residence bars SSI for the month"
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.211",
        "https://www.ecfr.gov/current/title-20/section-416.212",
    )

    def formula_1974_01_01(person, period, parameters):
        # A custody month can be partial at either end of a stay. Treat
        # all twelve reported months as a full calendar year in custody.
        full_year = person("is_incarcerated", period.this_year, options=[ADD]) == 12
        # The twelve answers also fit a stay that begins in January and ends
        # in December. Full months that somebody entered settle it.
        entered_full = (
            person(
                "ssi_in_public_institution_full_month",
                period.this_year,
                options=[ADD],
            )
            > 0
        )
        full_year = full_year & ~entered_full
        between_months = person("is_incarcerated", period.offset(-1, "month")) & person(
            "is_incarcerated", period.offset(1, "month")
        )
        # A person's own answer for this month stands, also a false one. A false for the
        # whole year counts as a blank.
        answered = _entered_status(
            person, period, "ssi_in_public_institution_full_month", whole_year=False
        )
        full_month = person("ssi_in_public_institution_full_month", period) | (
            person("is_incarcerated", period)
            & np.logical_not(answered)
            & (full_year | between_months)
        )
        # 416.211(a)(1) applies subject to the medical facility exception in
        # (b) and to 416.212, which continues SSI for a temporary stay.
        return (
            full_month
            & ~person("ssi_medical_facility_rate_applies", period)
            & ~person("ssi_temporary_institutionalization_applies", period)
        )
