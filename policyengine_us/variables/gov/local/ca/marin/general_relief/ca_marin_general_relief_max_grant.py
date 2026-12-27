from policyengine_us.model_api import *


class ca_marin_general_relief_max_grant(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Maximum Marin County General Relief cash aid amount"
    definition_period = MONTH
    defined_for = "in_marin"
    reference = (
        "https://marin.granicus.com/DocumentViewer.php?file=marin_ce4ed1aaf509aaf7176c360d26f8f1c6.pdf#page=17",
        # PDF pages 10 and 20-21 (Sections 1.3, 4.6.1 and 4.6.3).
        "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=20",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.ca.marin.general_relief
        person = spm_unit.members
        year = period.this_year
        # The couple grant ($636) goes only to two eligible applicants
        # (immigration-eligible and not receiving SSI/SSP) who are married to
        # each other: the head and spouse of one tax unit, both in this SPM
        # unit. Unmarried adults are separate cases (Section 4.6.3), so a
        # single adult who lives with a married couple is aided at the single
        # rate ($387). The Standards do not address mixed-eligibility couples,
        # so we assume the single rate (the barred spouse's income is still
        # counted via SPM-unit pooling per Section II.N).
        applicant = person("ca_marin_general_relief_eligible_person", period)
        head = person("is_tax_unit_head", year)
        spouse = person("is_tax_unit_spouse", year)
        spm_unit_id = person.spm_unit.reference_entity.members_entity_id
        head_applicant_unit = person.tax_unit.max(
            where(applicant & head, spm_unit_id, -1)
        )
        couple = applicant & spouse & (head_applicant_unit == spm_unit_id)
        # The unit's CAPI is left out when somebody without CAPI in their own
        # case applies. The grant is then for that case, so a couple with CAPI
        # of its own does not raise it.
        capi = person("ca_capi_person", year)
        couple_receives_capi = person.tax_unit.sum(capi * (head | spouse)) > 0
        capi_left_out = (spm_unit("ca_capi", year) > 0) & (
            spm_unit("ca_marin_general_relief_countable_capi", year) == 0
        )
        applying_couple = couple & ~(
            couple_receives_capi & spm_unit.project(capi_left_out)
        )
        return where(
            spm_unit.any(applying_couple),
            p.amount.married,
            p.amount.single,
        )
