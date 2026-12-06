from policyengine_us.model_api import *


class medicaid_ltss_is_initial_eligibility_determination(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS initial eligibility determination"
    definition_period = MONTH
    default_value = True
    documentation = (
        "Whether the modeled month is an initial LTSS eligibility "
        "determination. Defaults to initial eligibility, when current "
        "resources of both spouses are tested after the community spouse "
        "resource allowance. Set false only for months after eligibility "
        "was established during the same continuous LTSS period. In those "
        "months, community spouse resources are not deemed available and "
        "the applicant's own countable resources are tested against the "
        "individual resource limit under 42 USC 1396r-5(c)(4). For most "
        "states this input affects only applicants with a community spouse; "
        "however, in Idaho it also interacts with "
        "id_medicaid_ltss_applying_in_separation_month for non-FSI married "
        "couples where either spouse receives or is approved for SSI or AABD "
        "cash (IDAPA 16.03.05.762), where callers should set both spouses' "
        "timing inputs to false in post-separation continuing months (or set "
        "id_medicaid_ltss_applying_in_separation_month false for a delayed "
        "first application in a later calendar month). In Washington, "
        "set true again for a new determination after a break of at least "
        "30 consecutive days, and supply the new most-recent-period "
        "snapshot under WAC 182-513-1350(3)(b)(vi)(A) and 182-513-1355. "
        "In Maryland, explicitly setting this variable to true for a month "
        "anchors the start of the 6-month period under consideration for "
        "COMAR 10.09.24.04-1C, 10.09.24.07J(14)-(15) infrequent/irregular "
        "income exclusions, and 10.09.24.10D(8) spend-down budgeting; "
        "subsequent continuing institutional months (false) measure elapsed "
        "months modulo 6 from that explicit application anchor. In "
        "Massachusetts (130 CMR 520.029-.031), explicitly setting this "
        "variable to true similarly anchors the start of the 6-month "
        "medically needy deductible period when no retroactive coverage "
        "applies. In North "
        "Carolina, setting false for continuing Medicaid beneficiaries "
        "retains the Title II Social Security COLA disregard in April and "
        "subsequent months under NC DHHS Change Notice 03-26 until "
        "eligibility ends or the beneficiary qualifies without the disregard."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396r-5.htm",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=71",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1350",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1355",
    )
