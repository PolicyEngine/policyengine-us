from policyengine_us.model_api import *


class me_ccap_outside_family(Variable):
    value_type = bool
    entity = Person
    label = "Outside the child's Maine CCAP family"
    definition_period = MONTH
    defined_for = StateCode.ME
    default_value = False
    reference = (
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCSP%20Rules%2011.26.19.pdf#page=15",
        "https://www.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCAP%20Full%20Rule%208.18.2025_1.pdf",
    )
    documentation = (
        "Enter yes for each month outside the family and an explicit no "
        "in the month the person rejoins. No restores the ordinary inference. "
        "Use yes for an SPM unit member outside the "
        "child's family under Maine's family size chart (§3.C.2, now §2). "
        "Include an unmarried partner with no child in common and that "
        "partner's own children. Do not mark the child's other parent, a "
        "spouse or a registered domestic partner. With a legal guardian, "
        "foster parent or relative or close friend raising the child under "
        "a Child Protective Services plan, mark the carer and everyone "
        "else except the child. Under the earlier chart this also covers "
        "an adult acting in loco parentis when neither parent lives with "
        "the child. Through June 2024 the model infers this from two "
        "known absent parents. From January 2020 a resident adult's "
        "own-child count overrides that inference only if it covers every "
        "eligible child after allowing for other possible children in the "
        "household (§1(58) includes stepparents). July 2024 is a proxy "
        "for the chart change. "
        "Only the child's income counts. Omit an "
        "outside child's bill from spm_unit_pre_subsidy_childcare_expenses. "
        "Use separate SPM units for children in care from different families."
    )
