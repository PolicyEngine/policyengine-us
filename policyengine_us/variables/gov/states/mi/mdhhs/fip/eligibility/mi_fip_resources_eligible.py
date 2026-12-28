from policyengine_us.model_api import *


class mi_fip_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Michigan FIP based on resources"
    definition_period = MONTH
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/400.pdf#page=5",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/210.pdf#page=8",
        "https://www.legislature.mi.gov/documents/2025-2026/publicact/pdf/2026-PA-0021.pdf#page=158",
        "https://www.michigan.gov/mdhhs/-/media/Project/Websites/mdhhs/Inside-MDHHS/Reports-and-Statistics---Human-Services/State-Plans-and-Federal-Regulations/TANF_State_Plan_2023.pdf",
    )
    defined_for = StateCode.MI

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.fip

        # Count liquid financial assets explicitly. BEM 400 excludes several
        # non-liquid resources that are not yet modeled separately here.
        # Inputs are stored as float32, so compare whole cents with the limit.
        assets = round_to_cents(spm_unit("spm_unit_cash_assets", period.this_year))

        # Subtract the assets of SSI recipients and others outside the group.
        # The rest of the unit's total counts, whoever owns it.
        person = spm_unit.members
        components = spm_unit.simulation.tax_benefit_system.get_variable(
            "spm_unit_cash_assets"
        ).adds
        excluded = ~person("mi_fip_is_in_financial_group", period)
        person_assets = add(person, period.this_year, components)
        countable_assets = np.round(assets - spm_unit.sum(person_assets * excluded), 2)

        real_property = spm_unit("mi_fip_countable_real_property", period)
        return (countable_assets <= p.resources.limit) & (
            real_property <= p.resources.real_property_limit
        )
