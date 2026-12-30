from policyengine_us.model_api import *


class mn_msa_special_needs_total(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Supplemental Aid total special-needs allowance"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=129631",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dDocName=cm_0023&RevisionSelectionMethod=LatestReleased",
        "https://www.revisor.mn.gov/statutes/cite/256D.44",
        "https://www.dhs.state.mn.us/main/groups/county_access/documents/pub/mndhs-073585.pdf#page=4",
    )

    def formula(person, period, parameters):
        # CM 0023 keeps the representative payee fee in all settings.
        # One-time repairs and furnishings are separate payments, not
        # additions to the recurring standard used to determine eligibility.
        arrangement = person("mn_msa_payment_category", period)
        in_facility = arrangement == arrangement.possible_values.MEDICAID_FACILITY
        excluded = in_facility | person("mn_msa_special_needs_excluded_setting", period)
        representative_payee = person("mn_msa_representative_payee_fee", period)
        community_special_needs = add(
            person,
            period,
            [
                "mn_msa_restaurant_meal_allowance",
                "mn_msa_guardian_fee",
                "mn_msa_housing_assistance",
                "mn_msa_special_diet_allowance",
            ],
        )
        return representative_payee + where(excluded, 0, community_special_needs)
