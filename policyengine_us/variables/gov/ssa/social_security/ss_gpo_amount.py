from policyengine_us.model_api import *


class ss_gpo_amount(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Social Security Government Pension Offset amount"
    documentation = (
        "Annual amount by which spouse's and survivor's benefits are reduced "
        "for a full year of entitlement, for a pension from noncovered "
        "government employment, before limiting the reduction to those "
        "benefits. The monthly offset is rounded up to the next multiple of "
        "$0.10. Dependents and survivors benefits bear it only for their "
        "months of entitlement."
    )
    unit = USD
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title42/html/USCODE-2023-title42-chap7-subchapII-sec402.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0202608100",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.ssa.social_security.gpo
        if not p.in_effect:
            return 0
        monthly_pension = (
            person("noncovered_government_pension", period) / MONTHS_IN_YEAR
        )
        monthly_offset_dimes = np.ceil(np.round(p.rate * monthly_pension * 10, 6))
        return monthly_offset_dimes / 10 * MONTHS_IN_YEAR
