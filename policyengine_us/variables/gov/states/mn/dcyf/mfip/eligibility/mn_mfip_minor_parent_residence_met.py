from policyengine_us.model_api import *


class mn_mfip_minor_parent_residence_met(Variable):
    value_type = bool
    entity = Person
    label = "Minnesota MFIP minor parent meets an alternative residence condition"
    documentation = "Whether a minor parent lives in an approved adult-supervised supportive setting or meets a statutory residence exception. Co-residence with a linked adult parent or an identified adult nonparent caregiver is checked separately."
    definition_period = MONTH
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.14"
