from policyengine_us.model_api import *


class medicaid_ltss_received_blind_payments_before_age_65(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS applicant received blindness-based SSI or state-plan payments before age 65"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Month-scoped indicator that a blind Medicaid LTSS applicant age 65 "
        "or older received SSI or approved state-plan payments based on "
        "blindness for the month before attaining age 65, qualifying for "
        "continued Blind Work Expenses (BWE) after age 65 under federal SSI "
        "rules (20 CFR § 416.1112(c)(8) and POMS SI 00820.535). Applies in all "
        "SSI-method medically needy states including Virginia and Pennsylvania "
        "(per 42 U.S.C. § 1382a(b)(4)(A), 42 CFR § 435.831(b), 12VAC30-40-100, "
        "and approved State Plan VA-24-0004 / VA-23-0004), alongside each state's "
        "supplemental blind-Medicaid prior-receipt inputs (Virginia: "
        "va_medicaid_ltss_prior_blind_medicaid_or_state_plan_month_before_age_65 "
        "per DMAS S0820.535; Pennsylvania: "
        "pa_medicaid_ltss_prior_blind_ma_within_12m_before_age_65 and "
        "pa_medicaid_ltss_erroneously_denied_blind_ma_within_24m_before_age_65 "
        "per 55 Pa. Code § 181.132(5)). Distinct from "
        "medicaid_ltss_received_disability_payments_before_age_65, which "
        "governs nonblind disability-based payment history for post-65 IRWE. "
        "A monthly formula resets this input to False in unspecified months."
    )
    reference = (
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1112.htm",
        "https://secure.ssa.gov/poms.NSF/LNX/0500820535",
    )

    def formula(person, period, parameters):
        return False
