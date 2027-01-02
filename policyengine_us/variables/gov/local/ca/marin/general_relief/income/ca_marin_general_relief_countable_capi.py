from policyengine_us.model_api import *


class ca_marin_general_relief_countable_capi(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "CAPI counted for Marin County General Relief"
    definition_period = MONTH
    defined_for = "in_marin"
    reference = "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=21"

    def formula(spm_unit, period, parameters):
        # Through 2025 the separate-case test applies to the whole year.
        period = period.this_year
        person = spm_unit.members
        capi = person("ca_capi_person", period)
        # Section 4.6.3 gives unmarried partners separate cases.
        case_without_capi = person("ca_marin_general_relief_case_capi", period) == 0
        eligible_months = person(
            "ca_marin_general_relief_eligible_person", period, options=[ADD]
        )
        separate_case = spm_unit.any((eligible_months > 0) & case_without_capi)
        # Keep the resource-tested payment when no recipient is identified.
        identified = spm_unit.any(capi > 0)
        payment = spm_unit("ca_capi", period)
        return where(identified & separate_case, 0, payment / MONTHS_IN_YEAR)

    def formula_2026_01_01(spm_unit, period, parameters):
        # Section 4.8.2 counts income when received. Allocate the resource-tested
        # payment before excluding months so their shares are never redistributed.
        year = period.this_year
        payment = spm_unit("ca_capi", year)
        annual = add(spm_unit, year, ["ca_capi_person"])
        monthly = add(spm_unit, period, ["ca_capi_person"])
        share = where(
            annual > 0, monthly / where(annual > 0, annual, 1), 1 / MONTHS_IN_YEAR
        )

        person = spm_unit.members
        eligible = person("ca_marin_general_relief_eligible_person", period)
        case_without_capi = person("ca_marin_general_relief_case_capi", period) == 0
        separate_case = spm_unit.any(eligible & case_without_capi)
        return where((annual > 0) & separate_case, 0, payment * share)
