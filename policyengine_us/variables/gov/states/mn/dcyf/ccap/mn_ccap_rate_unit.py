from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.ccap.mn_ccap_provider_type import (
    MNCCAPProviderType,
)
from policyengine_us.variables.gov.states.mn.dcyf.ccap.mn_ccap_quality_rating import (
    MNCCAPQualityRating,
)


class MNCCAPRateUnit(Enum):
    WEEKLY = "Weekly"
    FULL_DAY = "Full day"
    HOURLY = "Hourly"
    LNL_HOURLY = "Legal non-licensed hourly"


class mn_ccap_rate_unit(Variable):
    value_type = Enum
    entity = Person
    possible_values = MNCCAPRateUnit
    default_value = MNCCAPRateUnit.HOURLY
    definition_period = MONTH
    label = "Minnesota CCAP rate unit"
    defined_for = StateCode.MN
    reference = (
        # Minn. Stat. 142E.17, subds. 1(f) and 6.
        "https://www.revisor.mn.gov/statutes/cite/142E.17",
        # Minnesota CCAP Policy Manual section 9.1.12.
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&RevisionSelectionMethod=LatestReleased&dDocName=CCAP_090112",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mn.dcyf.ccap.rate_unit
        rules_in_effect = parameters(
            period
        ).gov.states.mn.dcyf.ccap.certification_and_weekly_rules_in_effect
        if rules_in_effect:
            hours_per_week = person("mn_ccap_provider_hours_per_week", period)
            hours_per_day = person("mn_ccap_provider_hours_per_day", period)
        else:
            hours_per_week = person("childcare_hours_per_week", period.this_year)
            hours_per_day = person("childcare_hours_per_day", period.this_year)
        provider_type = person("mn_ccap_provider_type", period)
        # Section 9.9: weekly rate when authorized care exceeds 35 hours per
        # week; full-day rate when 35 or fewer hours per week but more than 5
        # hours per day; hourly otherwise.
        quality_rating = person("mn_ccap_quality_rating", period)
        age = person("age", period.this_year)
        # Only fractional January ages identify a birthday during the year.
        age_at_authorization = where(
            age == np.floor(age),
            age,
            age + (period.start.month - 1) / MONTHS_IN_YEAR,
        )
        in_school = person("mn_ccap_has_started_kindergarten", period)
        qualifying_hours = person("mn_ccap_qualifying_hours_per_week", period)
        expedited = person.spm_unit("mn_ccap_expedited_homeless_eligible", period)
        new_weekly_authorization = (
            (quality_rating != MNCCAPQualityRating.NONE)
            & (age_at_authorization >= 0)
            & (age_at_authorization < p.quality_weekly_age_limit)
            & ((qualifying_hours >= p.quality_weekly_hours_threshold) | expedited)
        )
        # An existing authorization can survive a birthday or loss of rating.
        continuing_weekly_authorization = (
            person("mn_ccap_has_weekly_authorization", period)
            & person.spm_unit("mn_ccap_enrolled", period)
            & ~person.spm_unit("mn_ccap_at_redetermination", period)
        )
        weekly_quality_care = (
            rules_in_effect
            & person("mn_ccap_weekly_schedule", period)
            & ~in_school
            & (new_weekly_authorization | continuing_weekly_authorization)
        )
        weekly = (hours_per_week > p.weekly_hours_threshold) | weekly_quality_care
        full_day = hours_per_day > p.daily_hours_threshold
        # Legal non-licensed providers are paid only on an hourly basis.
        is_lnl = provider_type == MNCCAPProviderType.LEGAL_NON_LICENSED
        return select(
            [
                is_lnl,
                weekly,
                full_day,
            ],
            [
                MNCCAPRateUnit.LNL_HOURLY,
                MNCCAPRateUnit.WEEKLY,
                MNCCAPRateUnit.FULL_DAY,
            ],
            default=MNCCAPRateUnit.HOURLY,
        )
