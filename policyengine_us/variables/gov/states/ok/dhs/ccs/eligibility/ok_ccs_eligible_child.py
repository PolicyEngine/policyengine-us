from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ok.dhs.ccs.eligibility.ok_ccs_certified_assets import (
    certifications,
)


class ok_ccs_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Oklahoma Child Care Subsidy eligible child"
    documentation = (
        "The latest asset certification marks an application or renewal. "
        "Without one, assume continuing care for the school-age pause. "
        "Use month-end rules for the January 12, 2026 reopening."
    )
    definition_period = MONTH
    defined_for = StateCode.OK
    reference = (
        "https://oklahoma.gov/okdhs/shutdown.html",
        "https://oklahoma.gov/okdhs/newsroom/2025/december/12102025.html",
        "https://oklahoma.gov/okdhs/newsroom/2026/january/comm01072026.html",
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-40-7-3",
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-40-7-5",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/searchcenter/okdhsformresults/c-4-b.pdf#page=1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ok.dhs.ccs.eligibility
        age = person("age", period.this_year)
        # A child is eligible through the day before their 13th birthday; a
        # child with disabilities or under court supervision is eligible
        # through the day before their 19th birthday (OAC 340:40-7-3).
        # is_disabled proxies OAC 340:40-7-3.1 disability verification.
        # The grace period through the next renewal remains unmodeled.
        is_disabled = person("is_disabled", period.this_year)
        under_court_supervision = person("is_under_court_supervision", period.this_year)
        age_limit = where(
            is_disabled | under_court_supervision,
            p.disabled_child_age_limit,
            p.child_age_limit,
        )
        age_eligible = age < age_limit
        # Only the child for whom care is requested must meet citizenship
        # and alienage requirements (OAC 340:40-7-5(c)).
        immigration_eligible = person(
            "is_ccdf_immigration_eligible_child", period.this_year
        )

        # Keep the decision for each child until the family renews.
        paused = np.zeros(person.count, dtype=bool)
        eligibility = parameters.gov.states.ok.dhs.ccs.eligibility
        for month, assets in certifications(person.spm_unit, period):
            paused = where(
                assets >= 0,
                _school_age_pause_applies(person, month, eligibility),
                paused,
            )
        return age_eligible & immigration_eligible & ~paused


def _school_age_pause_applies(person, month, eligibility):
    year = month.this_year
    age = person("age", year)
    pause_age = eligibility.school_age_pause_age(month.stop)
    expanded = eligibility.expanded_pause_exceptions(month.stop)
    # The November notice covers ages 6 and up. January narrows it to 9-12.
    under_limit = age < eligibility.child_age_limit(month.start)
    affected = (age >= pause_age) & where(expanded, under_limit, True)

    financial = person("ok_ccs_financial_exemption", month)
    exception = person("ok_ccs_school_age_pause_exception", month)
    reasons = exception.possible_values
    exempt = (
        person("is_in_foster_care", month)
        | (financial == financial.possible_values.ADOPTED_FROM_FOSTER_CARE)
        | (exception == reasons.ADOPTION)
        | (exception == reasons.SPECIAL_NEEDS_RATE)
        | person("is_homeless_child", year)
        | person.household("is_homeless", year)
    )
    additional = person("is_disabled", year) | (exception == reasons.EMERGENCY_TANF)
    return affected & ~(exempt | (expanded & additional))
