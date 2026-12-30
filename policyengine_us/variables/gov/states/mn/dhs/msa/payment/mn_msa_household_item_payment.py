from policyengine_us.model_api import *


class mn_msa_household_item_payment(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Supplemental Aid one-time household item payment"
    definition_period = MONTH
    defined_for = StateCode.MN
    unit = USD
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128737",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=129633",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dDocName=cm_002309&RevisionSelectionMethod=LatestReleased",
    )
    documentation = (
        "The limit applies to the approved item. When a client cannot finance a "
        "cost above the limit, the agency cannot issue the payment."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mn.dhs.msa.special_needs.household_item
        item = person("mn_msa_household_item", period)
        cap = p.maximum[item]
        cost = max_(person("mn_msa_household_item_cost", period), 0)
        elapsed = person("mn_msa_household_item_months_since_payment", period)
        repeat_exception = person("mn_msa_household_item_repeat_exception", period)
        eligible = (elapsed < 0) | (elapsed >= p.repeat_interval) | repeat_exception
        financed = (cost <= cap) | person("mn_msa_household_item_excess_funded", period)
        return eligible * financed * min_(cost, cap)
