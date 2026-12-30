from policyengine_us.model_api import *


class mn_msa_special_diet_allowance(Variable):
    value_type = float
    entity = Person
    label = "Minnesota Supplemental Aid monthly special diet allowance"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256D.44#stat.256D.44.5",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128740",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&dID=128745",
        "https://www.dhs.state.mn.us/main/idcplg?IdcService=GET_DYNAMIC_CONVERSION&RevisionSelectionMethod=LatestReleased&dDocName=cm_002312",
    )

    def formula_2015_10_01(person, period, parameters):
        # The SNAP series starts in October 2015. CM 0023.12 uses each
        # October's one-person allotment through September, including
        # $204 during the temporary January to September 2021 SNAP increase.
        october = period.offset(-9, MONTH).this_year.start.offset(9, MONTH)
        allotment = parameters(october).gov.usda.snap.max_allotment.main
        base = allotment.CONTIGUOUS_US["1"]
        rate = parameters(period).gov.states.mn.dhs.msa.special_needs.special_diet.rate
        first = person("mn_msa_special_diet", period)
        second = person("mn_msa_second_special_diet", period)
        relationship = person("mn_msa_diet_relationship", period)
        relation = relationship.possible_values
        diet = first.possible_values
        pair = (first != diet.NONE) & (second != diet.NONE) & (first != second)
        first_rate = rate[first]
        second_rate = rate[second]
        combined_rate = select(
            [
                pair & (relationship == relation.MUTUALLY_EXCLUSIVE),
                pair & (relationship == relation.SEPARATE),
            ],
            [0, first_rate + second_rate],
            default=max_(first_rate, second_rate),
        )
        additional = where(
            pair, max_(0, person("mn_msa_additional_diet_allowance", period)), 0
        )
        category = person("mn_msa_payment_category", period)
        excluded = person("mn_msa_special_needs_excluded_setting", period) | (
            category == category.possible_values.MEDICAID_FACILITY
        )
        return where(excluded, 0, base * combined_rate + additional)
