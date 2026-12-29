from policyengine_us.model_api import *


class ny_agi(Variable):
    value_type = float
    entity = TaxUnit
    label = "NY adjusted gross income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/regulations/new-york/20-NYCRR-132.1",
        "https://www.nysenate.gov/legislation/laws/TAX/612",
        "https://www.tax.ny.gov/pdf/2024/inc/it225i_2024.pdf",
    )
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        # IT-201 line 19a remains the federal base for credits.
        agi = (
            tax_unit("ny_recomputed_federal_agi", period)
            + tax_unit("ny_additions", period)
            - tax_unit("ny_subtractions", period)
        )
        if period.start.year < 2019:
            return agi

        # IT-225 A-119 and S-136 for modified pre-2019 agreements.
        person = tax_unit.members
        p = parameters(period).gov.irs.ald.alimony_expense
        old_agreement = p.divorce_year_threshold.calc(person("divorce_year", period))
        elected = (
            old_agreement
            * person("alimony_agreement_adopts_repeal", period)
            * person("ny_alimony_agreement_adopts_section_612_w", period)
            * ~person("is_tax_unit_dependent", period)
        )
        net = person("alimony_income", period) - person("alimony_expense", period)
        return agi + tax_unit.sum(elected * net)
