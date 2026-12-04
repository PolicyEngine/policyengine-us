from policyengine_us.model_api import *


class noncovered_pension(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Pension from employment not covered by Social Security"
    documentation = (
        "Annual pension based on employment that did not pay Social Security "
        "taxes, such as some state and local government jobs. It drives the "
        "Windfall Elimination Provision and Government Pension Offset, which "
        "apply through 2023. The Windfall Elimination Provision limit treats "
        "the whole pension as attributable to noncovered service after 1956. "
        "When supplied, dependents and survivors benefit inputs are treated "
        "as amounts before the Government Pension Offset."
    )
    unit = USD
    default_value = 0
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title42/html/USCODE-2023-title42-chap7-subchapII-sec415.htm",
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title42/html/USCODE-2023-title42-chap7-subchapII-sec402.htm",
    )
