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
        # PDF pages 596-597 and 642
        "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=596",
    )

    def formula(spm_unit, period):
        total_per_child = add(spm_unit, period, ["ak_ccap_benefit_per_child"])
        return _benefit_after_copay(spm_unit, period, total_per_child)

    def formula_2021_01_01(spm_unit, period, parameters):
        ak = parameters(period).gov.states.ak
        in_home = ak.dpa.ccap.in_home_care
        cap = in_home.wage_multiplier * ak.minimum_wage * in_home.monthly_hours

        person = spm_unit.members
        provider_type = person("ak_ccap_provider_type", period)
        approved_in_home = provider_type == AKCCAPProviderType.APPROVED_IN_HOME
        authorized_rate = person("ak_ccap_authorized_rate_per_child", period)
        in_home_total = spm_unit.sum(where(approved_in_home, authorized_rate, 0))

        # Alaska IN! supplements may exceed the monthly maximum.
        total_per_child = add(spm_unit, period, ["ak_ccap_benefit_per_child"])
        capped_total = total_per_child - max_(0, in_home_total - cap)
        return _benefit_after_copay(spm_unit, period, capped_total)


def _benefit_after_copay(spm_unit, period, total_per_child):
    pre_subsidy_childcare_expenses = spm_unit(
        "spm_unit_pre_subsidy_childcare_expenses", period
    )
    copay = spm_unit("ak_ccap_copay", period)
    capped = min_(pre_subsidy_childcare_expenses, total_per_child)
    return max_(0, capped - copay)
