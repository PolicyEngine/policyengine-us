from policyengine_us.model_api import *


class NMLIHEAPEmploymentPayFrequency(Enum):
    WEEKLY = "Weekly"
    BIWEEKLY = "Every two weeks"
    UNSPECIFIED = "Unspecified"


class nm_liheap_employment_pay_frequency(Variable):
    value_type = Enum
    entity = Person
    definition_period = YEAR
    label = "New Mexico LIHEAP employment pay frequency"
    possible_values = NMLIHEAPEmploymentPayFrequency
    default_value = NMLIHEAPEmploymentPayFrequency.UNSPECIFIED
    defined_for = StateCode.NM
    documentation = (
        "Optional pay frequency for a full month of recurring wages on one "
        "schedule. The employment income input represents 52 weekly or 26 "
        "biweekly checks at the recent average gross pay. Leave unspecified "
        "for other schedules or if pay frequency is unknown."
    )
    # 8.150.520.12 B(4) NMAC
    reference = "https://www.srca.nm.gov/parts/title08/08.150.0520.html"
