from policyengine_us.model_api import *


class va_medicaid_ltss_is_qualifying_foster_care_18_to_20(Variable):
    value_type = bool
    entity = Person
    label = "Virginia institutional resident ages 18-20 in qualifying foster care or adoption assistance"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicates that an unmarried non-ABD institutionalized individual "
        "ages 18 through 20 in Virginia meets the adoption assistance or "
        "foster care covered-group definition under DMAS M0330.501 (enabling "
        "300% special-income institutional eligibility outside an ICF/IID "
        "with a $1,000 individual resource limit). Ordinary nursing-facility "
        "residents ages 18-20 without ABD status, ICF/IID placement, or "
        "qualifying foster care / adoption assistance do not qualify on age "
        "alone."
    )
    reference = (
        "https://www.dmas.virginia.gov/media/4xfhxvvq/chapter-m03-covered-groups-requirements-10-1-26.pdf#page=174",
    )
