from policyengine_us.model_api import *


class mn_mfip_five_year_bar_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Minnesota MFIP recipient has an individual TANF waiting-period exemption"
    documentation = "Whether a qualified noncitizen meets a TANF waiting-period exception not captured by the immigration status, such as qualifying United States military service or family connection."
    definition_period = MONTH
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.11#stat.142G.11.1"
