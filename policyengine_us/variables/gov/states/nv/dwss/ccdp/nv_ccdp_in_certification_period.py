from policyengine_us.model_api import *


class nv_ccdp_in_certification_period(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.NV
    label = "Nevada CCDP certificate is open between eligibility determinations"
    reference = (
        "https://www.ecfr.gov/current/title-45/section-98.21#p-98.21(a)(1)(i)",
        "https://prod.dss.nv.gov/siteassets/dwss.nv.gov/ccdp-annual-income-changes-2026_1.pdf#page=4",
    )
