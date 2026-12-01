from policyengine_us.model_api import *


class nh_fanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Hampshire FANF resources eligible"
    definition_period = MONTH
    quantity_type = STOCK
    reference = (
        "https://gc.nh.gov/rsa/html/xii/167/167-79.htm",
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
        "https://www.dhhs.nh.gov/fam_htm/html/403_resource_limits_fam.htm",
        "https://www.dhhs.nh.gov/sr_htm/html/sr_97-03_dated_02_97.htm",
        "https://www.dhhs.nh.gov/sites/g/files/ehbemt476/files/documents2/tanf-state-plan.pdf#page=25",
    )
    defined_for = StateCode.NH

    def formula(spm_unit, period, parameters):
        year = period.this_year
        january = year.first_month
        p = parameters(january).gov.states.nh.dhhs.fanf.resources
        resources = spm_unit("spm_unit_cash_assets", year)
        is_enrolled = spm_unit("is_tanf_enrolled", january)
        limit = where(is_enrolled, p.recipient_limit, p.applicant_limit)
        return resources < limit

    def formula_2023_05_24(spm_unit, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.fanf.resources
        resources = spm_unit("spm_unit_cash_assets", period.this_year)
        is_recipient = spm_unit("nh_fanf_current_or_recent_recipient", period)
        limit = where(is_recipient, p.recipient_limit, p.applicant_limit)
        # RSA 167:79 III(f): countable resources must be below the limit.
        return resources < limit
