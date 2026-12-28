from policyengine_us.model_api import *


class ct_c4k(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    defined_for = "ct_c4k_eligible"
    label = "Connecticut Care 4 Kids subsidy amount"
    reference = (
        "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_17bSubtitle_17b-749Section_17b-749-13/",
        "https://www.ctoec.org/care-4-kids-regulations/#rates",
        "https://www.ctoec.org/care-4-kids-regulations/#17b-749-13",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ct.oec.c4k
        person = spm_unit.members
        eligible_child = person("ct_c4k_eligible_child", period)
        weekly_rate = person("ct_c4k_payment_rate", period)
        # A child is in care if eligible or if hours of care are entered.
        has_hours = person("childcare_hours_per_week", period.this_year) > 0
        in_care = eligible_child | (person("is_child", period.this_year) & has_hours)

        charge_name = "pre_subsidy_childcare_expenses"
        charge = person(charge_name, period)
        family_total = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        bill = where(family_total > 0, family_total, spm_unit.sum(charge))

        # An omitted charge is -0.0. An entered 0 is free care when another
        # child in care has a charge.
        has_child_charge = has_input_for_period(
            person.simulation, charge_name, period.this_year
        ) & spm_unit.any(in_care & (charge > 0))
        itemized = in_care & ~np.signbit(charge) & spm_unit.project(has_child_charge)

        # 17b-749-13(a)(3) pays each eligible child the lesser of the rate and
        # the provider's charge. An ineligible child has no rate.
        child_cost = min_(weekly_rate * p.weeks_per_month, charge)
        itemized_cost = spm_unit.sum(where(itemized, child_cost, 0))

        # The rest of the bill can't be told apart by child. The other children
        # in care share it equally, and only eligible children's shares count.
        other = in_care & ~itemized
        other_bill = max_(bill - spm_unit.sum(where(itemized, charge, 0)), 0)
        eligible_share = spm_unit.sum(other & eligible_child) / max_(
            spm_unit.sum(other), 1
        )
        other_rate = spm_unit.sum(where(other, weekly_rate, 0)) * p.weeks_per_month
        other_cost = min_(other_rate, other_bill * eligible_share)
        capped_cost = min_(itemized_cost + other_cost, bill)

        family_fee = spm_unit("ct_c4k_family_fee", period)
        return max_(capped_cost - family_fee, 0)
