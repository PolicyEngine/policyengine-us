from policyengine_us.model_api import *


class mn_msa_housing_assistance(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Supplemental Aid housing allowance under § 256D.44 Subd. 5(g)"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MN
    documentation = (
        "From July 2016 through June 2020, the housing allowance uses the "
        "one-person SNAP maximum in effect on the most recent July 1. "
        "From July 2020, the housing allowance uses the individual SSI "
        "federal benefit rate in effect on the most recent July 1."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256D.44",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dDocName=cm_002324&RevisionSelectionMethod=LatestReleased",
        "https://www.revisor.mn.gov/laws/2017/1/6/laws.2.20.0",
        "https://www.dhs.state.mn.us/main/groups/county_access/documents/pub/dhs-310362.pdf#page=17",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mn.dhs.msa.housing_assistance
        ssi_fbr = parameters(period).gov.ssa.ssi.amount.individual
        eligible = person("mn_msa_housing_assistance_eligible", period)
        return eligible * ssi_fbr * p.fbr_multiplier

    def formula_2016_07_01(person, period, parameters):
        # July 2016 is the first July in the SNAP allotment table.
        july_1 = period.offset(-6, MONTH).this_year.start.offset(6, MONTH)
        allotment = parameters(july_1).gov.usda.snap.max_allotment.main
        eligible = person("mn_msa_housing_assistance_eligible", period)
        return eligible * allotment.CONTIGUOUS_US["1"]

    def formula_2020_07_01(person, period, parameters):
        # The SSI rate in effect on July 1 applies through the following June.
        july_1 = period.offset(-6, MONTH).this_year.start.offset(6, MONTH)
        p = parameters(period).gov.states.mn.dhs.msa.housing_assistance
        ssi_fbr = parameters(july_1).gov.ssa.ssi.amount.individual
        eligible = person("mn_msa_housing_assistance_eligible", period)
        return eligible * ssi_fbr * p.fbr_multiplier
