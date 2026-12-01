from policyengine_us.model_api import *


class spm_unit_benefits(Variable):
    value_type = float
    entity = SPMUnit
    label = "Benefits"
    definition_period = YEAR
    unit = USD

    def formula(spm_unit, period, parameters):
        p = parameters(period)
        # A reform that pays a new benefit adds it to this parameter rather
        # than redefining this variable, so it counts every baseline program.
        benefits = list(p.gov.household.spm_unit_benefits)
        # From 2024, child care subsidies lower the expense in
        # spm_unit_capped_work_childcare_expenses instead of adding to
        # resources. That expense has no formula before 2024, so these three
        # stay resources until then.
        if period.start.year >= 2024:
            benefits = [
                benefit
                for benefit in benefits
                if benefit
                not in (
                    "co_ccap_subsidy",
                    "wa_child_care_subsidies",
                    "wv_child_care_subsidies",
                )
            ]
        if p.gov.contrib.ubi_center.flat_tax.deduct_ptc:
            benefits.append("assigned_aca_ptc")
        # The SPM's capped value of housing assistance. It stays out of the
        # parameter so that no other aggregate can read an SPM valuation cap.
        if not p.gov.hud.abolition:
            benefits.append("spm_unit_capped_housing_subsidy")
        return add(spm_unit, period, benefits)
