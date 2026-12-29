from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.eligibility.work_requirements.meets_snap_work_requirements_person import (
    follows_tanf_work_rule,
)


class is_snap_abawd_countable_month(Variable):
    value_type = bool
    entity = Person
    label = "Month counts toward the person's SNAP ABAWD time limit"
    definition_period = MONTH
    reference = "https://www.govinfo.gov/content/pkg/CFR-2026-title7-vol4/pdf/CFR-2026-title7-vol4-sec273-24.pdf"

    def formula(person, period, parameters):
        p = parameters(period).gov.usda.snap.work_requirements.abawd
        if p.time_limit_suspended:
            return False
        receives_snap = person.spm_unit("snap", period) > 0
        return (
            receives_snap
            & ~person("is_snap_excluded_member", period)
            & ~person("is_fulfilling_snap_abawd_work_requirement", period)
            & ~person("is_snap_abawd_exempt", period)
            & ~person("has_snap_abawd_household_child", period)
            # 7 CFR 273.24(b) counts only nonexempt months.
            & ~follows_tanf_work_rule(person, period, parameters)
        )
