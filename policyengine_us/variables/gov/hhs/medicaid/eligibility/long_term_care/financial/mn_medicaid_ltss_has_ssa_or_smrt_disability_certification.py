from policyengine_us.model_api import *


class mn_medicaid_ltss_has_ssa_or_smrt_disability_certification(Variable):
    value_type = bool
    entity = Person
    label = "Minnesota Medicaid LTSS resident has SSA or SMRT disability certification"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a Minnesota institutional resident is certified as disabled "
        "by the Social Security Administration (SSA) or Minnesota State "
        "Medical Review Team (SMRT), required alongside an individual plan of "
        "rehabilitation to claim the $80 special disabled work allowance "
        "under Minn. Stat. § 256B.36 and MN DHS EPM § 2.4.2.5.1. Explicit "
        "SSI disability (is_ssi_disabled) and active SSDI entitlement also "
        "establish SSA certification automatically; generic is_disabled does "
        "not."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256B.36",
        "https://hcopub.dhs.state.mn.us/epm/2_4_2_5_1.htm",
    )

    def formula(person, period, parameters):
        return False
