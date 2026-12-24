from policyengine_us.model_api import *


class ne_child_care_subsidy_nontraditional_hours(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Nebraska Child Care Subsidy family needs care during verified nontraditional hours"
    documentation = "Nontraditional hours run from 7 p.m. through 7 a.m. and all day on Saturday and Sunday."
    defined_for = StateCode.NE
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=17"
