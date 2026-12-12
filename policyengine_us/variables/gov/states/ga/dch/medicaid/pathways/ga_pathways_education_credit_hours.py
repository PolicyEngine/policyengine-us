from policyengine_us.model_api import *


class ga_pathways_education_credit_hours(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.GA
    label = "Georgia Pathways higher education or vocational course credits"
    reference = "https://pathways.georgia.gov/community-engagement/community-engagement-resources"
