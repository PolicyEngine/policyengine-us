from policyengine_us.model_api import *


class mn_mfip_minor_parent_emancipated(Variable):
    value_type = bool
    entity = Person
    label = "Minnesota MFIP parent under 18 has married or been emancipated"
    documentation = "Whether the parent has ever married or been legally emancipated."
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.02#stat.142G.02.65"
