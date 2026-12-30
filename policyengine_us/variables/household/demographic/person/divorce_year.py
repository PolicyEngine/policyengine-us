from policyengine_us.model_api import *


class divorce_year(Variable):
    value_type = int
    entity = Person
    label = "Year of the divorce or separation agreement"
    documentation = (
        "The year in which the divorce or separation instrument that sets "
        "the alimony was executed. If the alimony rests on a separation "
        "agreement signed in one year and the divorce became final in a "
        "later one, enter the year of the agreement. For an older agreement "
        "that was changed after 2018 to follow the new federal rule, set "
        "alimony_agreement_adopts_repeal as well."
    )
    reference = "https://www.law.cornell.edu/uscode/text/26/215"
    definition_period = YEAR
    default_value = 2010
