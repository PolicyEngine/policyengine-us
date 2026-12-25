from policyengine_us.model_api import *


class mi_fip_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Michigan FIP based on resources"
    definition_period = MONTH
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/400.pdf",
        "https://www.legislature.mi.gov/documents/2025-2026/publicact/pdf/2026-PA-0021.pdf#page=158",
    )
    defined_for = StateCode.MI

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.fip

        # Count liquid financial assets explicitly. BEM 400 excludes several
        # non-liquid resources that are not yet modeled separately here.
        assets = spm_unit("spm_unit_cash_assets", period.this_year)

        return assets <= p.resources.limit

    def formula_2011_10_01(spm_unit, period, parameters):
        resources = parameters(period).gov.states.mi.mdhhs.fip.resources
        cash_eligible = mi_fip_resources_eligible.formula(spm_unit, period, parameters)
        assessed_property = spm_unit("mi_fip_countable_real_property", period)
        return cash_eligible & (assessed_property <= resources.real_property_limit)
