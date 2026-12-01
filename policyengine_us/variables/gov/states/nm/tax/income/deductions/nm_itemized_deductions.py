from policyengine_us.model_api import *


class nm_itemized_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Mexico itemized deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/1afc56af-ea90-4d48-82e5-1f9aeb43255a/PITbook2022.pdf",
        # NMSA 1978 7-2-2(N)(2): itemized deductions allowed under the IRC.
        "https://www.nmlegis.gov/Sessions/23%20Regular/final/HB0368.pdf#page=7",
        "https://realfile.tax.newmexico.gov/2025pit-1-ins.pdf#page=25",
    )
    defined_for = StateCode.NM

    def formula(tax_unit, period):
        return tax_unit("total_itemized_taxable_income_deductions", period)

    def formula_2019(tax_unit, period, parameters):
        p = parameters(period).gov.irs.deductions.itemized.limitation
        # From 2026 the allowed federal total is net of section 68.
        total_before_limit = "total_itemized_taxable_income_deductions"
        federal_total_name = (
            "itemized_taxable_income_deductions"
            if p.obbb.applies
            else total_before_limit
        )
        federal_total = tax_unit(federal_total_name, period)

        # A supplied Schedule A total already includes the claimed SALT.
        simulation = tax_unit.simulation
        if has_input_for_period(simulation, federal_total_name, period) or (
            p.obbb.applies
            and has_input_for_period(simulation, total_before_limit, period)
        ):
            return federal_total

        # Restore SALT excluded by the federal simulation's available-income cap.
        schedule_a_salt = tax_unit("nm_schedule_a_salt", period)
        modeled_salt = max_(0, tax_unit("salt_deduction", period))
        return federal_total + max_(0, schedule_a_salt - modeled_salt)
