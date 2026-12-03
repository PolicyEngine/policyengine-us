from policyengine_us.model_api import *


class medicaid_ltss_csra_resources_awaiting_transfer(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS applicant-held CSRA resources awaiting transfer"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Countable resources still titled to the institutionalized spouse "
        "during a continuing eligibility month that represent the protected "
        "community spouse resource allowance awaiting transfer within an "
        "active statutory transfer window (New Jersey's 90-day or extended "
        "transfer period under N.J.A.C. 10:71-4.8(a)3; Florida's disregard "
        "prior to the first scheduled complete redetermination under DCF ESS "
        "§1640.0315; Colorado's transfer window before the next "
        "redetermination under 10 CCR 2505-10 § 8.100.7.M.3; Ohio's 12-month "
        "transfer period from initial approval under Ohio Admin. Code "
        "5160:1-6-04(E)(8); Oregon's 90-day transfer period with good-cause "
        "extensions under OAR 461-160-0580(3); Alabama's 12-month "
        "transfer period under Ala. Admin. Code r. 560-X-25-.16(12); "
        "Georgia's transfer period through the first annual review under "
        "GA DHS Medicaid Policy Manual § 2502; Indiana's 90-day transfer "
        "period under 42 USC 1396r-5(f)(1) and IHCPPM Chapter 2600; and "
        "Idaho's 60-day RTA protected transfer period with extensions for "
        "participant circumstances under IDAPA 16.03.05.747-.748). "
        "Eligibility for the transfer window assumes any state procedural "
        "prerequisites are met (such as New Jersey's written intent-to-"
        "transfer attestation under N.J.A.C. 10:71-4.8(a)3, Oregon's intent-"
        "to-transfer indication and any good-cause extension under OAR "
        "461-160-0580(3), and Colorado's earlier expiration if the community "
        "spouse becomes institutionalized under § 8.100.7.M.3). The disregard "
        "is capped at the applicable CSRA limit and expires when the window "
        "lapses and this input returns to zero."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#f_1",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-4-8",
        "https://ffic.myflfamilies.com/manual/1630.pdf#page=16",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-04",
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=329896",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.16",
    )
