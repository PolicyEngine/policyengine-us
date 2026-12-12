from policyengine_us.model_api import *


class or_medicaid_ltss_is_acute_care_only_determination(Variable):
    value_type = bool
    entity = Person
    label = "Oregon Medicaid LTSS acute-care-only coverage determination"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Flags whether an Oregon institutional OSIPM application requests "
        "acute-care-only coverage (rather than nursing-facility or hospital "
        "swing-bed long-term services and supports). Because Oregon hospitals "
        "can bill Medicaid for nursing-facility-level swing-bed care (Oregon "
        "SPA OR-23-0040, page 4), medicaid_ltss_is_hospital_inpatient alone "
        "does not establish acute-care-only status. Only acute-care-only "
        "determinations may apply Oregon's dependent-relative home-equity "
        "exemption under OAR 461-145-0220(2)(a)(B)(i) without contravening "
        "the federal 42 USC 1396p(f) LTSS payment bar."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396p#f",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0220",
        "https://www.medicaid.gov/medicaid/spa/downloads/OR-23-0040.pdf#page=4",
    )
