from policyengine_us.model_api import *


class mn_msa_nonrecurring_special_needs(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Supplemental Aid separate nonrecurring special needs payment"
    definition_period = MONTH
    defined_for = StateCode.MN
    unit = USD
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=129631",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dDocName=cm_0023&RevisionSelectionMethod=LatestReleased",
    )
    documentation = (
        "Count the approved expenses only in their payment month. They cannot "
        "establish eligibility for MSA. An application and county approval are "
        "required, including emergency approval when applicable."
    )

    def formula(person, period):
        category = person("mn_msa_payment_category", period)
        excluded = person("mn_msa_special_needs_excluded_setting", period) | (
            category == category.possible_values.MEDICAID_FACILITY
        )
        repairs = person("mn_msa_home_repair_payment", period)
        furnishing = person("mn_msa_household_item_payment", period)
        return where(excluded, 0, repairs + furnishing)
