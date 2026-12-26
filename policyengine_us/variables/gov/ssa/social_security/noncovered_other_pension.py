from policyengine_us.model_api import *


class noncovered_other_pension(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Pension from other employment not covered by Social Security"
    documentation = (
        "Annual pension based on employment that did not pay Social Security "
        "taxes, other than federal, state or local government service, such "
        "as a foreign pension. It counts toward noncovered_pension for the "
        "Windfall Elimination Provision, but the Government Pension Offset "
        "does not apply to it."
    )
    unit = USD
    default_value = 0
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title42/html/USCODE-2023-title42-chap7-subchapII-sec415.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0202608100",
    )
