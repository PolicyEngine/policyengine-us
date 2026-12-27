from policyengine_us.model_api import *


class federal_work_study_pay(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Federal Work-Study pay"
    documentation = (
        "The part of employment_income that is Federal Work-Study pay. When nothing "
        "is entered, all wages of a participant "
        "(is_federal_work_study_participant) are assumed to be Federal Work-Study "
        "pay. Enter the amount for a participant who also has another job. Pay from "
        "a state's or a school's own work-study program doesn't belong here."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/34/part-675",
        "https://uscode.house.gov/us/usc/t20/s1087uu/",
    )

    def formula(person, period, parameters):
        participant = person("is_federal_work_study_participant", period)
        return participant * max_(person("employment_income", period), 0)
