from policyengine_us.model_api import *


class az_tanf_cash_assets(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arizona TANF countable cash assets"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH

    default_value = -1
    documentation = "Enter monthly cash or leave at -1 to use annual cash assets."

    def formula(spm_unit, period, parameters):
        return -1


class az_tanf_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arizona TANF SPM unit non-home real estate equity"
    documentation = (
        "Supply the sum of positive equity in the unit's ownership shares "
        "before Arizona TANF exclusions. At -1, use reported household "
        "equity if the household contains only this SPM unit. Enter each unit's "
        "share separately when a household contains multiple units."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    reference = "https://apps.azsos.gov/public_services/Title_06/6-12.pdf#page=21"

    default_value = -1

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve cents before subtracting a large exclusion.
        self.dtype = np.float64

    def formula(spm_unit, period, parameters):
        return -1


class az_tanf_excluded_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arizona TANF excluded non-home real estate equity"
    documentation = (
        "The portion of the unit's positive equity that is unavailable or "
        "excluded in this month, including equity covered by a qualifying "
        "good-faith sale agreement during its six-month exclusion period."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    reference = "https://apps.azsos.gov/public_services/Title_06/6-12.pdf#page=22"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve cents before subtracting a large exclusion.
        self.dtype = np.float64

    def formula(spm_unit, period, parameters):
        return spm_unit.filled_array(0)


class az_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Arizona TANF resources eligible"
    definition_period = MONTH
    reference = (
        "https://des.az.gov/sites/default/files/dl/tanf_state_plan_oct_2023.pdf#page=20",
        "https://dbmefaapolicy.azdes.gov/FAA4/Real_Property_-_Not_for_Sale.html",
        "https://dbmefaapolicy.azdes.gov/FAA6/Maximum_CA_Resource_Limit.html",
    )
    defined_for = StateCode.AZ

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.az.hhs.tanf.resources
        # Inputs are stored as float32, so compare whole cents with the limit.
        resources = round_to_cents(spm_unit("spm_unit_cash_assets", period.this_year))
        return resources <= p.limit

    def formula_1997_08_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.az.hhs.tanf.resources
        cash = spm_unit("az_tanf_cash_assets", period)
        equity = spm_unit("az_tanf_real_estate_equity", period)
        cash = where(
            cash == -1, spm_unit("spm_unit_cash_assets", period.this_year), cash
        )
        only_unit = spm_unit.nb_persons() == spm_unit.household.nb_persons()
        household_equity = spm_unit.household(
            "household_other_real_estate_equity", period.this_year
        )
        equity = where(equity == -1, where(only_unit, household_equity, 0), equity)
        excluded = spm_unit("az_tanf_excluded_real_estate_equity", period)
        countable_equity = max_(equity - max_(excluded, 0), 0)
        resources = np.round(cash.astype(np.float64) + countable_equity, 2)
        return resources <= p.limit
