from policyengine_us.model_api import *


class GeorgiaPathwaysEducationType(Enum):
    HIGHER_EDUCATION = "Higher education"
    VOCATIONAL_TRAINING = "Vocational educational training"
    HIGH_DEMAND_VOCATIONAL_TRAINING = (
        "Technical College System of Georgia High Demand Career Initiative"
    )


class ga_pathways_education_type(Variable):
    value_type = Enum
    possible_values = GeorgiaPathwaysEducationType
    default_value = GeorgiaPathwaysEducationType.HIGHER_EDUCATION
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.GA
    label = "Type of education reported for Georgia Pathways course credits"
    reference = "https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ga-pthwys-to-cvrge-wftc-overlay-09252026.pdf#page=18"
