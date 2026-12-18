from policyengine_us.model_api import *


class ar_gambling_loss_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arkansas gambling loss deduction"
    unit = USD
    documentation = (
        "Gambling losses, deductible to the extent of gambling winnings "
        "reported on the same return and not subject to the 2% limitation "
        "on miscellaneous itemized deductions."
    )
    definition_period = YEAR
    reference = (
        # PDF pages 9-10
        "https://www.arkleg.state.ar.us/Acts/FTPDocument?path=%2FACTS%2F2017R%2FPublic%2F&file=155.pdf&ddBienniumSession=2017%2F2017R#page=9",
        "https://www.arkleg.state.ar.us/Acts/FTPDocument?path=%2FACTS%2F2007%2FPublic%2F&file=732.pdf&ddBienniumSession=2007%2F2007R#page=5",
        "https://www.dfa.arkansas.gov/wp-content/uploads/208-GamblingIncomeExpenses.pdf#page=1",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=22",
    )
    defined_for = StateCode.AR

    def formula(tax_unit, period, parameters):
        # Ark. Code § 26-51-424(a)(2)(B), as amended by Act 155 of 2017, § 21,
        # for tax years beginning on or after January 1, 2015 (§ 25): gambling
        # losses are deductible to the extent of gambling winnings and are not
        # subject to the 2% floor on miscellaneous itemized deductions, so the
        # deduction sits outside ar_misc_deduction_{joint,indiv}.
        # Ark. Code § 26-51-1310(f)(3) bars losses on Arkansas electronic
        # games of skill. DFA Subject 208 excludes winnings from these games
        # before July 1, 2019. The annual gambling inputs identify neither
        # the game nor the date, so we cannot isolate these amounts.
        person = tax_unit.members
        is_filer = ~person("is_tax_unit_dependent", period)
        losses = tax_unit.sum(where(is_filer, person("gambling_losses", period), 0))
        winnings = tax_unit.sum(where(is_filer, person("gambling_winnings", period), 0))
        return min_(losses, winnings)
