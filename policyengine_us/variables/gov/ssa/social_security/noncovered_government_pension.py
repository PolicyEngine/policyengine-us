from policyengine_us.model_api import *


class noncovered_government_pension(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Pension from government employment not covered by Social Security"
    documentation = (
        "Annual pension based on federal, state or local government "
        "employment that did not pay Social Security taxes. The Government "
        "Pension Offset applies to it through 2023, and it counts toward "
        "noncovered_pension for the Windfall Elimination Provision."
    )
    unit = USD
    default_value = 0
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title42/html/USCODE-2023-title42-chap7-subchapII-sec402.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0202608100",
    )
