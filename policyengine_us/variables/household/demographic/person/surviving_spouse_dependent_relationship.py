from policyengine_us.model_api import *


class SurvivingSpouseDependentRelationship(Enum):
    UNKNOWN = "Relationship to the filer is unknown"
    CHILD = "Son, daughter, stepson or stepdaughter of the filer"
    OTHER = "Other relationship to the filer, including a foster child"


class surviving_spouse_dependent_relationship(Variable):
    value_type = Enum
    possible_values = SurvivingSpouseDependentRelationship
    default_value = SurvivingSpouseDependentRelationship.UNKNOWN
    entity = Person
    definition_period = YEAR
    label = "Dependent's relationship to the tax unit head for surviving spouse status"
    documentation = (
        "Relationship of the dependent to the head of their tax unit. Use CHILD "
        "for a biological or adopted child or a stepchild, and OTHER for a "
        "foster child or any other known relationship."
    )
    reference = "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=15"
