from policyengine_us.model_api import *


class mt_tanf_immigration_exempt_from_five_year_bar(Variable):
    value_type = bool
    entity = Person
    label = "Meets an individual Montana TANF immigration exemption"
    documentation = (
        "True in a month when an individual exception confers TANF immigration "
        "eligibility, such as verified qualifying military service or family "
        "relationship, eligibility under a Compact of Free Association, or "
        "refugee-like eligibility that is still in effect. This includes "
        "covered humanitarian parole and refugee eligibility retained after "
        "adjustment to permanent residence. Verify any applicable service, "
        "relationship, lawful residence and time limits before setting true."
    )
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title8/pdf/USCODE-2024-title8-chap14-subchapI-sec1613.pdf",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF301.2.pdf#page=5",
    )

    def formula(person, period, parameters):
        # Eligibility can expire, so use only the supplied month or year.
        return person.filled_array(False)
