from policyengine_us.model_api import *


class nh_fanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Hampshire FANF resources eligible"
    definition_period = MONTH
    reference = (
        "https://gc.nh.gov/rsa/html/xii/167/167-79.htm",
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
        "https://www.dhhs.nh.gov/fam_htm/html/403_resource_limits_fam.htm",
        "https://www.dhhs.nh.gov/sr_htm/html/sr_97-03_dated_02_97.htm",
        "https://www.dhhs.nh.gov/sites/g/files/ehbemt476/files/documents2/tanf-state-plan.pdf#page=25",
    )
    defined_for = StateCode.NH

    def formula(spm_unit, period, parameters):
        # NOTE: One vehicle per adult is excluded regardless of value.
        # Resource limits differ for applicants ($1,000) vs recipients ($5,000 as of 07/01/22)
        p = parameters(period).gov.states.nh.dhhs.fanf.resources
        resources = spm_unit("spm_unit_cash_assets", period.this_year)
        # He-W 656.06(a)(1) also treats an applicant who received FANF in any
        # one of the previous 6 months as a recipient.
        is_recipient = spm_unit("nh_fanf_current_or_recent_recipient", period)
        limit = where(is_recipient, p.recipient_limit, p.applicant_limit)
        # For a family that keeps the earlier rules, January's enrollment sets the
        # limit for the year. See nh_fanf_uses_earlier_rules.
        january = period.this_year.first_month
        p_january = parameters(january).gov.states.nh.dhhs.fanf.resources
        limit_from_january = where(
            spm_unit("is_tanf_enrolled", january),
            p_january.recipient_limit,
            p_january.applicant_limit,
        )
        earlier_rules = spm_unit("nh_fanf_uses_earlier_rules", period)
        limit = where(earlier_rules, limit_from_january, limit)
        # RSA 167:79 III(f): countable resources "shall be less than" the limit.
        return resources < limit
