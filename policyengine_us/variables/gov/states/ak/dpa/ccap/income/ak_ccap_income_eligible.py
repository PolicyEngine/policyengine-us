from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ak.dpa.ccap._fics import (
    family_size,
    fics_groups,
    months_since_certification,
)
from policyengine_us.variables.gov.states.ak.dpa.ccap.eligibility.ak_ccap_family_member import (
    ccap_smi,
)


class ak_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Alaska CCAP based on income"
    definition_period = MONTH
    defined_for = StateCode.AK
    reference = (
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=907",
        # PDF pages 195, 250, 288, 290.
        "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=195",
        "https://aws.state.ak.us/OnlinePublicNotices/Notices/Attachment.aspx?id=164625#page=8",
        "https://content.govdelivery.com/attachments/AKDHSS/2026/12/01/file_attachments/3878494/FAMILY%20CCAP%20Policies%20and%20Procedures%20Manual%20eff120126.pdf#page=73",
    )

    def formula(spm_unit, period, parameters):
        p = parameters.gov.states.ak.dpa.ccap.income
        countable = spm_unit("ak_ccap_countable_income", period)
        certified = spm_unit("ak_ccap_countable_income_at_certification", period)
        running = months_since_certification(spm_unit, period) > 0
        # Manual §4070-4 A.1 counts parents and minor children, excluding
        # co-resident relatives when the parent links identify the family.
        size = family_size(spm_unit, period)
        smi = ccap_smi(spm_unit, period, parameters)
        current = period.start.date

        def income_limit(instant, selected, fics_smi):
            rate = p.smi_rate(instant)
            return where(
                fics_smi > 0,
                np.floor(fics_smi * rate + 0.5),
                smi[selected] * rate,
            )

        eligible = np.empty(countable.shape, dtype=bool)
        for instant, selected, fics_smi in fics_groups(spm_unit, period, parameters):
            limit = income_limit(instant, selected, fics_smi)
            if p.smi_rate(current) > p.smi_rate(instant):
                # From December 1, 2026, 7 AAC 41.305(a) bars a new determination
                # during the twelve months while income is within 105 percent of
                # the SMI in 7 AAC 41.335(b). A family above its limit at
                # certification had none to keep.
                raised = income_limit(
                    current, selected, p.fics_smi(current).calc(size[selected])
                )
                keeps = running[selected] & (certified[selected] <= limit)
                limit = where(keeps, raised, limit)
            eligible[selected] = countable[selected] <= limit
        return eligible
