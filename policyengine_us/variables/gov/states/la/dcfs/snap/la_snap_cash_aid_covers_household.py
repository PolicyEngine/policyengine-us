from policyengine_us.model_api import *


class la_snap_cash_aid_covers_household(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Louisiana SNAP household covered by unpaid FITAP or a kinship care subsidy"
    documentation = (
        "Whether every SNAP member gets cash aid or SSI, and somebody's aid is of "
        "the kind in la_snap_cash_aid_recipient."
    )
    definition_period = MONTH
    defined_for = StateCode.LA
    reference = (
        "https://public.powerdms.com/LADCFS/documents/398402",
        "https://www.ecfr.gov/current/title-7/section-273.2#p-273.2(j)(2)(i)",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        recipient = person("la_snap_cash_aid_recipient", period)
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        # E-282-SNAP-PO leaves ineligible noncitizens and students out.
        left_out = person("is_snap_excluded_member", period)
        return spm_unit.any(recipient & ~left_out) & spm_unit.all(
            recipient | receives_ssi | left_out
        )
