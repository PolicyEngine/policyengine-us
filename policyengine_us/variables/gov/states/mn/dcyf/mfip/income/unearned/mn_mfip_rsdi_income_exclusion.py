from policyengine_us.model_api import *


class mn_mfip_rsdi_income_exclusion(Variable):
    value_type = float
    entity = Person
    label = "Minnesota MFIP RSDI income exclusion"
    unit = USD
    documentation = (
        "Social Security is a yearly input, so each month has a twelfth of it, "
        "even when benefits start during the year."
    )
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256P.06#stat.256P.06.3",
        "https://www.revisor.mn.gov/laws/2023/0/70/#laws.10.79.0",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=148783",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&RevisionSelectionMethod=LatestReleased&dDocName=cm_00171545",
    )

    def formula_2024_09_01(person, period, parameters):
        rsdi = person("social_security", period)
        ssi_individual_maximum = parameters(period).gov.ssa.ssi.amount.individual
        return min_(max_(rsdi, 0), ssi_individual_maximum)
