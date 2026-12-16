from policyengine_us.model_api import *


class mn_mfip_rsdi_income_exclusion(Variable):
    value_type = float
    entity = Person
    label = "Minnesota MFIP RSDI income exclusion"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256P.06#stat.256P.06.3",
        "https://www.revisor.mn.gov/laws/2024/0/115/#laws.18.23.0",
        "https://www.revisor.mn.gov/statutes/cite/645.02",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&RevisionSelectionMethod=LatestReleased&dDocName=cm_00171545",
    )

    def formula_2024_07_01(person, period, parameters):
        rsdi = person("social_security", period)
        ssi_individual_maximum = parameters(period).gov.ssa.ssi.amount.individual
        return min_(max_(rsdi, 0), ssi_individual_maximum)
