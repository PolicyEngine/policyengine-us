from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


class nd_ccap_base_subsidy(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "North Dakota CCAP base subsidy"
    definition_period = MONTH
    defined_for = "nd_ccap_eligible"
    reference = "https://www.nd.gov/dhs/policymanuals/40028/Content/400_28_100_05.htm"

    def formula(spm_unit, period, parameters):
        # Registration fees (annual enrollment fees CCAP pays directly to
        # C/E/K/M/F/G/H providers, up to $150 per child per calendar year,
        # 400-28-130-15-15) are not modeled: they are a separate provider
        # payment outside the monthly care subsidy, and we don't track whether a
        # provider charges a registration fee or its amount at the moment.
        person = spm_unit.members
        # Apply the provider ceiling to each child's charge before taking
        # the single family co-payment (400-28-100-05).
        if has_input_for_period(
            spm_unit.simulation, "pre_subsidy_childcare_expenses", period.this_year
        ):
            charge = person("pre_subsidy_childcare_expenses", period)
        else:
            # Estimate only when the bill is pooled. Children attending care
            # share the bill even when CCAP cannot pay for their share.
            bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
            attending = spm_unit.sum(person("nd_ccap_child_in_care", period))
            charge = spm_unit.project(bill / max_(attending, 1))
        payable = person("nd_ccap_child_in_payable_care", period)
        rate = person("nd_ccap_state_max_rate", period)
        capped_expenses = spm_unit.sum(min_(max_(charge, 0), rate) * payable)
        copay = spm_unit("nd_ccap_copay", period)
        return max_(capped_expenses - copay, 0)
