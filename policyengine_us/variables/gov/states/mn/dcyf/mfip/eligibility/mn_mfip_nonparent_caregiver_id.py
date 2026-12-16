from policyengine_us.model_api import *


class mn_mfip_nonparent_caregiver_id(Variable):
    value_type = int
    entity = Person
    label = "Minnesota MFIP nonparent caregiver's person ID"
    documentation = "Person ID of an adult co-resident legal custodian, guardian or eligible relative who provides care and support to this child when no parent lives with the child. Zero means unknown."
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.02#stat.142G.02.12"
