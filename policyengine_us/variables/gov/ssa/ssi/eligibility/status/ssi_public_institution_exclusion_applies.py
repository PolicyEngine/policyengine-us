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
        # Somebody is a resident throughout a month only if the stay covers all
        # of it, (a)(2). Custody in single months doesn't show that, so only an
        # entered full month bars them. Custody in all twelve months of a
        # calendar year counts as a full year.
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
        # A person's own answer for this month stands, also a false one. A false for the
        # whole year counts as a blank.
        answered = _entered_status(
            person, period, "ssi_in_public_institution_full_month", whole_year=False
        )
        full_month = person("ssi_in_public_institution_full_month", period) | (
            full_year & np.logical_not(answered)
        )
        # 416.211(a)(1) applies subject to the medical facility exception in
        # (b) and to 416.212, which continues SSI for a temporary stay.
        return (
            full_month
            & ~person("ssi_medical_facility_rate_applies", period)
            & ~person("ssi_temporary_institutionalization_applies", period)
        )
