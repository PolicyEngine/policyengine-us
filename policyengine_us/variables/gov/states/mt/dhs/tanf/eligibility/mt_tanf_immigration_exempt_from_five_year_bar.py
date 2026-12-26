from policyengine_us.model_api import *


class mt_tanf_immigration_exempt_from_five_year_bar(Variable):
    value_type = bool
    entity = Person
    label = "Meets an individual Montana TANF immigration exemption"
    documentation = (
        "True in a month when an individual exception confers TANF immigration "
        "eligibility, such as verified qualifying military service or family "
        "relationship, covered humanitarian parole or refugee eligibility "
        "retained after adjustment to permanent residence. For trafficking "
        "victims verify HHS certification (a letter for a child). Only report "
        "months within any applicable eligibility window, including the "
        "seven-year limit for refugee-like eligibility."
    )
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title8/pdf/USCODE-2024-title8-chap14-subchapI-sec1613.pdf",
        # PDF pages 5-11
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF301.2.pdf#page=5",
    )

    def formula(person, period, parameters):
        # Eligibility can expire, so use only the supplied month or year.
        return person.filled_array(False)
