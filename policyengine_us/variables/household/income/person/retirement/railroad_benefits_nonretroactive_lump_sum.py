from policyengine_us.model_api import *


class railroad_benefits_nonretroactive_lump_sum(Variable):
    value_type = float
    entity = Person
    label = "Nonretroactive Railroad Retirement lump-sum payments"
    unit = USD
    definition_period = YEAR
    # Core divides annual awards across months and skips input carryover.
    calculate_output = calculate_output_divide
    default_value = 0
    documentation = (
        "Annual one-time Railroad Retirement Board payments other than retroactive "
        "annuity awards, such as lump-sum death payments. Include these payments "
        "in railroad_benefits. Leave out amounts reported in "
        "railroad_benefits_retroactive_lump_sum."
    )
    reference = (
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_25.htm",
        "https://ndlegis.gov/prod/acdata/pdf/75-02-01.3.pdf#page=5",
        "https://dfs.wyo.gov/about/policy-manuals/snap-and-power-policy-manual/",
        "https://www.twc.texas.gov/sites/default/files/ogc/mtg22/commission-meeting-materials-09.13.22-item8-fr-ch809-child-care-services-twc.pdf#page=72",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=13",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0030",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0002",
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title45/html/USCODE-2023-title45-chap9-subchapIV-sec231e.htm",
    )
