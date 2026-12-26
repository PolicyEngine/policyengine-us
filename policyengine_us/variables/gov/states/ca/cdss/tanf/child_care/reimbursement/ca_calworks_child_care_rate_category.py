from policyengine_us.model_api import *


class CaCalworksChildCareRateCategory(Enum):
    FULL_TIME_DAILY = "Full-time daily"
    FULL_TIME_WEEKLY = "Full-time weekly"
    FULL_TIME_MONTHLY = "Full-time monthly"
    PART_TIME_HOURLY = "Part-time hourly"
    PART_TIME_WEEKLY = "Part-time weekly"
    PART_TIME_MONTHLY = "Part-time monthly"


class ca_calworks_child_care_rate_category(Variable):
    value_type = Enum
    possible_values = CaCalworksChildCareRateCategory
    default_value = CaCalworksChildCareRateCategory.PART_TIME_WEEKLY
    entity = Person
    label = "California CalWORKs Child Care reimbursement rate category"
    definition_period = MONTH
    defined_for = StateCode.CA
    reference = (
        "https://rcscc.adm.dss.ca.gov/index.aspx",
        "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/CCBs/2024/CCB_24-04.pdf#page=3",
    )

    def formula(person, period, parameters):
        time_category = person("ca_calworks_child_care_time_category", period)
        time_categories = time_category.possible_values
        full_time = person("ca_calworks_child_care_full_time", period)
        weekly = time_category == time_categories.WEEKLY
        # The state publishes no part-time daily or full-time hourly ceiling.
        return select(
            [
                time_category == time_categories.DAILY,
                time_category == time_categories.HOURLY,
                weekly & full_time,
                weekly,
                full_time,
            ],
            [
                CaCalworksChildCareRateCategory.FULL_TIME_DAILY,
                CaCalworksChildCareRateCategory.PART_TIME_HOURLY,
                CaCalworksChildCareRateCategory.FULL_TIME_WEEKLY,
                CaCalworksChildCareRateCategory.PART_TIME_WEEKLY,
                CaCalworksChildCareRateCategory.FULL_TIME_MONTHLY,
            ],
            default=CaCalworksChildCareRateCategory.PART_TIME_MONTHLY,
        )
