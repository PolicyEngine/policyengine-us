from policyengine_us.model_api import *


class nv_ccdp_protective_care_activity_waiver(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.NV
    label = "Nevada CCDP approved a protective-services activity waiver for the child"
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/ACF-118_CCDF_FFY_2025-2027_For_Nevada__3.pdf#page=21"
