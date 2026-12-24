from policyengine_us.model_api import *


class AKCCAPAgeGroup(Enum):
    INFANT = "Infant"
    TODDLER = "Toddler"
    PRESCHOOL = "Preschool"
    SCHOOL_AGE = "School age"


class ak_ccap_age_group(Variable):
    value_type = Enum
    entity = Person
    possible_values = AKCCAPAgeGroup
    default_value = AKCCAPAgeGroup.PRESCHOOL
    definition_period = MONTH
    label = "Alaska CCAP age group"
    defined_for = StateCode.AK
    reference = (
        "https://health.alaska.gov/media/wsvhl3v3/ccap-rate-schedule.pdf#page=1",
        "https://aws.state.ak.us/OnlinePublicNotices/Notices/Attachment.aspx?id=164625#page=7",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dpa.ccap.age_group
        age_in_months = person("age", period.this_year) * MONTHS_IN_YEAR
        # The December 2026 schedule uses SCHOOL_AGE for eligible minors ages 13–17.
        return p.months.calc(age_in_months)
