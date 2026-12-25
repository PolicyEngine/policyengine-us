from policyengine_us.model_api import *


class sd_medicaid_ltss_is_acute_care_only_hospital_stay(Variable):
    value_type = bool
    entity = Person
    label = "South Dakota hospital stay is acute-care-only (not swing-bed LTSS)"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a South Dakota hospital inpatient "
        "(medicaid_ltss_is_hospital_inpatient=True) is receiving acute-care-"
        "only inpatient hospital services rather than hospital swing-bed "
        "long-term care services. Under 42 USC 1396p(f)(1)(A), South Dakota "
        "State Plan Attachment 2.6-A Supplement 17, and the South Dakota "
        "Medicaid Swing Bed Billing Manual (p. 2), swing-bed care is covered "
        "as long-term care subject to the $752,000 home-equity payment bar, "
        "so only explicitly flagged acute-care-only hospital stays are exempt "
        "from the home-equity bar. Defaults to False each month."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396p#f_1",
        "https://dss.sd.gov/docs/medicaid/providers/billingmanuals/Institutional/Swing_Bed_Manual.pdf#page=2",
        "https://dss.sd.gov/docs/medicaid/medicaidstateplan/2_Coverage_And_Eligibility/2.6/Attachment_A_Supplement_17_Home_Equity_Disqualification_for_Long_Term_Care.pdf#page=1",
    )

    def formula(person, period, parameters):
        return False
