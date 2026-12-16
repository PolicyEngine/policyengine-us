from policyengine_us.model_api import *


class nd_tanf_forwarded_child_support(Variable):
    value_type = float
    entity = Person
    label = "Child support forwarded for a non-household member under North Dakota TANF"
    documentation = "Portion of that person's monthly child support received and used for a non-household member's care. When the share is unspecified, report the lesser of the equal share and the amount used. Report dollars separately from assigned or agency-disbursed support."
    unit = USD
    definition_period = MONTH
    reference = "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_25.htm"
    defined_for = StateCode.ND
