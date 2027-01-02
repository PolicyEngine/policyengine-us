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
        # PDF pages 10 and 20-21 (Sections 1.3, 1.5, 4.6.1 and 4.6.3).
        "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=20",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.ca.marin.general_relief.amount
        person = spm_unit.members
        # Unmarried adults who live together are separate cases (Section
        # 4.6.3). Each case has its own grant: $387 for one applicant and $636
        # for two spouses who both apply (Section 1.3). The Standards do not
        # address mixed-eligibility couples, so we assume the single rate for
        # the spouse who applies (the barred spouse's income is still counted
        # via SPM-unit pooling per Section II.N). The same holds for a couple
        # of whom only one spouse has months of aid left (Section 1.5).
        applicant = person("ca_marin_general_relief_payable_person", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        # Spouses share a tax unit, or a marital unit if they file separately.
        # Both must be in this SPM unit.
        spm_unit_id = person.spm_unit.reference_entity.members_entity_id
        couple = False
        for group, member in (
            (person.tax_unit, applicant & head_or_spouse),
            (person.marital_unit, applicant),
        ):
            shared_unit = group.max(where(member, spm_unit_id, -1))
            in_shared_unit = member & (shared_unit == spm_unit_id)
            couple = couple | (in_shared_unit & (group.sum(in_shared_unit) == 2))
        separate = person.spm_unit("ca_marin_general_relief_separate_spouses", period)
        grant = where(couple & ~separate, p.married / 2, p.single)
        grants = spm_unit.sum(applicant * grant)
        # Without an applicant no aid is paid, and the income test keeps the
        # single rate.
        return where(grants > 0, grants, p.single)
