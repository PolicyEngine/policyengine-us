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
        rate = person("nd_ccap_state_max_rate", period)
        year = period.this_year
        has_input = has_input_for_period(
            spm_unit.simulation, "pre_subsidy_childcare_expenses", year
        )
        annual_charge = person("pre_subsidy_childcare_expenses", year)
        # Core stores omitted charges as -0.0. A reported zero is free care.
        omitted = (annual_charge == 0) & np.signbit(annual_charge)
        in_care = person("nd_ccap_child_in_care", period)
        reported = has_input & ~omitted & in_care
        known = where(reported, max_(annual_charge, 0) / MONTHS_IN_YEAR, 0)
        bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        balance = max_(bill - spm_unit.sum(known), 0)
        # Allocate before applying exclusions. Even an excluded attendee
        # accounts for part of the bill, and a reported zero is final.
        weight = rate * (in_care & ~reported)
        total = spm_unit.sum(weight)
        charge = known + weight * spm_unit.project(balance / where(total > 0, total, 1))
        payable = person("nd_ccap_child_in_payable_care", period)
        capped_expenses = spm_unit.sum(min_(charge, rate) * payable)
        copay = spm_unit("nd_ccap_copay", period)
        return max_(capped_expenses - copay, 0)
