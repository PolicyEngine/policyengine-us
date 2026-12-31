from policyengine_us.model_api import *


class noncovered_pension(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Pension from employment not covered by Social Security"
    documentation = (
        "Annual pension based on any employment that did not pay Social "
        "Security taxes: government pensions, which the Government Pension "
        "Offset also reads, plus other pensions such as foreign ones. The "
        "Windfall Elimination Provision, which applies through 2023, reads "
        "this total and treats the whole pension as attributable to "
        "noncovered service after 1956. The provision currently changes only "
        "ss_pia, which no benefit amount reads yet; reported benefits and "
        "the supplied-record calculator do not apply it."
    )
    unit = USD
    adds = ["noncovered_government_pension", "noncovered_other_pension"]
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title42/html/USCODE-2023-title42-chap7-subchapII-sec415.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0300605360",
    )
