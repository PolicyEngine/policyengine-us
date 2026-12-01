from policyengine_us.model_api import *


class ky_ssp(Variable):
    value_type = float
    entity = Person
    label = "Kentucky State Supplementary Payment"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.KY
    exhaustive_parameter_dependencies = "gov.states.ky.dcbs.ssp"
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/921/002/015/",
        "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=7671",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLV.pdf#page=5",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ky.pdf#page=1",
    )

    def formula(person, period, parameters):
        shortfall = person("ky_ssp_payment_shortfall", period)
        eligible = person("ky_ssp_eligible", period)
        return max_(0, shortfall) * eligible
