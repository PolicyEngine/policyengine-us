from policyengine_us.model_api import *


class ne_standard_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "NE standard deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=77-2716.01",
        "https://revenue.nebraska.gov/files/doc/tax-forms/2021/f_1040n_booklet.pdf",
        "https://revenue.nebraska.gov/files/doc/2022_Ne_Individual_Income_Tax_Booklet_8-307-2022_final_5.pdf",
    )
    defined_for = StateCode.NE

    def formula(tax_unit, period, parameters):
        base_state_sd = tax_unit("ne_base_standard_deduction", period)
        base_fed_sd = tax_unit("basic_standard_deduction", period)
        smaller_base_sd = min_(base_state_sd, base_fed_sd)
        p = parameters(period).gov.states.ne.tax.income.deductions.standard
        filing_status = tax_unit("filing_status", period)
        additional_per_box = p.additional_amount[filing_status]
        aged_blind_count = tax_unit("aged_blind_count", period)
        # Neb. Rev. Stat. 77-2716.01 allows the increase "for each additional
        # amount allowed on the federal return". The federal amount is the same
        # for every box, so either every box has one or none does. The size of
        # the Nebraska increase doesn't depend on the size of the federal one.
        federal_additional_sd = tax_unit("additional_standard_deduction", period)
        # 26 U.S.C. 63(c)(6)(A) sets a separate filer's whole federal standard
        # deduction to zero when the spouse itemizes. The federal return then
        # allows no additional amount, although the variable above has one.
        federal_sd = tax_unit("standard_deduction", period)
        allowed = (federal_additional_sd > 0) & (federal_sd > 0)
        allowed_count = where(allowed, aged_blind_count, 0)
        additional_sd = additional_per_box * allowed_count
        return smaller_base_sd + additional_sd
