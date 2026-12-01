from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ak.dpa.ccap.rates.ak_ccap_provider_type import (
    AKCCAPProviderType,
)


class ak_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Alaska CCAP monthly benefit"
    definition_period = MONTH
    defined_for = "ak_ccap_eligible"
    reference = (
        # PDF pages 851 and 909
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=851",
        # PDF pages 596-597, 616 and 642
        "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=596",
    )

    def formula(spm_unit, period, parameters):
        ak = parameters(period).gov.states.ak
        in_home = ak.dpa.ccap.in_home_care
        cap = in_home.wage_multiplier * ak.minimum_wage * in_home.monthly_hours

        person = spm_unit.members
        provider_type = person("ak_ccap_provider_type", period)
        eligible_child = person("ak_ccap_child_eligible", period)
        uses_approved_in_home = spm_unit.any(
            eligible_child & (provider_type == AKCCAPProviderType.APPROVED_IN_HOME)
        )

        supplement = add(spm_unit, period, ["ak_ccap_special_needs_supplement"])
        total_per_child = add(spm_unit, period, ["ak_ccap_benefit_per_child"])
        regular_cost = total_per_child - supplement
        eligible_cost = where(
            uses_approved_in_home, min_(regular_cost, cap), regular_cost
        )

        bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        copay = spm_unit("ak_ccap_copay", period)
        regular_payment = max_(0, min_(bill, eligible_cost) - copay)
        return regular_payment + supplement
