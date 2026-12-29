from policyengine_us.model_api import *


class tn_ecf_choices_worker_requirements_met(Variable):
    value_type = bool
    entity = Person
    label = "Verified Tennessee ECF CHOICES worker waiver conditions"
    definition_period = MONTH
    defined_for = StateCode.TN
    documentation = (
        "Report only months when TennCare confirms a qualifying intellectual "
        "disability beginning before age 18 or developmental disability before "
        "age 22, the target population, nursing facility level of care or risk "
        "of institutionalization, an available slot and receipt of ECF CHOICES "
        "services. This also certifies SSI conditions apart from earnings and "
        "the financial tests modeled here, no other Medicaid category conferring "
        "LTSS, and satisfaction of transfer and other special asset rules. "
        "Report HCBS as the monthly Medicaid LTSS setting and annual receipt "
        "of Medicaid long-term care services separately."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-01-.31",
    )

    def formula(person, period, parameters):
        # A slot and service receipt must be confirmed for this month.
        return False
