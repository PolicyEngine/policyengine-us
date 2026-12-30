from policyengine_us.model_api import *


class mn_msa_restaurant_meal_allowance(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Supplemental Aid monthly restaurant meal allowance"
    definition_period = MONTH
    defined_for = StateCode.MN
    unit = USD
    reference = (
        "https://www.revisor.mn.gov/statutes/2016/cite/256D.44#stat.256D.44.5",
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=129636",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dDocName=cm_002318&RevisionSelectionMethod=LatestReleased",
    )
    documentation = (
        "The restaurant allowance increases the recurring standard for the "
        "protected group. The special-needs total excludes people in disqualified "
        "settings."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mn.dhs.msa.special_needs.restaurant_meals
        continuous = person("mn_msa_restaurant_meals_continuous", period)
        meals = person("mn_msa_restaurant_meals_per_day", period)
        return continuous * (meals >= p.minimum_daily_meals) * p.amount
