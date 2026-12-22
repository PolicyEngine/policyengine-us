from policyengine_us.model_api import *


class va_claims_eitc_or_low_income_credit(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Claims the Virginia low-income credit or EITC over the items that bar them"
    documentation = (
        "Whether the filer gives up the age deduction, the additional "
        "exemption for blind or aged taxpayers, and the National Guard, "
        "military basic pay and federal and state employee subtractions, and "
        "each dependent forgoes the additional exemption for blind or aged "
        "taxpayers on their own return, to claim the Credit for Low-Income "
        "Individuals or the Virginia Earned Income Credit. The filer does so "
        "when that lowers Virginia income tax."
    )
    definition_period = YEAR
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-339.8/",
        # PDF pages 16, 32
        "https://www.tax.virginia.gov/sites/default/files/vatax-pdf/2026-760-instructions.pdf#page=16",
    )
    defined_for = StateCode.VA

    def formula(tax_unit, period, parameters):
        # Va. Code 58.1-339.8(D) allows no credit under subsection B when the
        # filer, the spouse or a dependent claims any of those items. The filer
        # takes whichever gives the lower tax ("Claim the credit that benefits
        # you the most", 2026 Form 760 instructions, PDF page 32).
        p = parameters(period).gov.states.va.tax.income.subtractions
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        dependent = person("is_tax_unit_dependent", period)
        aged_or_blind = person("is_irs_aged", period) | person("is_blind", period)
        # Inputs that can give the head or spouse a barred item: the aged or
        # blind exemption, the age deduction, and the National Guard, military
        # basic pay and federal and state employee subtractions.
        filer_item = filer & (
            aged_or_blind
            | (person("age", period) >= p.age_deduction.age_minimum)
            | (person("va_national_guard_pay", period) > 0)
            | (person("military_basic_pay", period) > 0)
            | (person("state_or_federal_salary", period) > 0)
        )
        # A dependent's item is the aged or blind exemption on their own
        # return (va_low_income_tax_credit_eligible).
        dependent_item = dependent & aged_or_blind
        has_barred_item = tax_unit.any(filer_item | dependent_item)
        # Without a barred item both ways give the same tax, so the filer
        # keeps the default and no branch is calculated.
        if not has_barred_item.any():
            return has_barred_item
        simulation = tax_unit.simulation
        claiming_name = "va_claims_eitc_or_low_income_credit"
        not_claiming_name = "va_forgoes_eitc_or_low_income_credit"
        sentinel = object()
        previous_claiming = simulation.branches.get(claiming_name, sentinel)
        claiming_branch = None
        try:
            claiming_branch = get_override_branch(
                simulation,
                claiming_name,
                period,
                {
                    "va_claims_eitc_or_low_income_credit": np.ones(
                        (tax_unit.count,), dtype=bool
                    )
                },
            )
            # Without a federal EITC or a low-income credit once the items are
            # given up, claiming gives up the items for nothing.
            low_income_credit = claiming_branch.calculate(
                "va_low_income_tax_credit", period
            )
            may_gain_credit = (tax_unit("eitc", period) > 0) | (low_income_credit > 0)
            has_choice = has_barred_item & may_gain_credit
            if not has_choice.any():
                return has_choice
            tax_if_claiming = claiming_branch.calculate("va_income_tax", period)
        finally:
            if previous_claiming is sentinel:
                if claiming_branch is None:
                    simulation.branches.pop(claiming_name, None)
                elif (
                    claiming_branch is not simulation
                    and simulation.branches.get(claiming_name) is claiming_branch
                ):
                    del simulation.branches[claiming_name]
            else:
                simulation.branches[claiming_name] = previous_claiming

        previous_not_claiming = simulation.branches.get(not_claiming_name, sentinel)
        not_claiming_branch = None
        try:
            not_claiming_branch = get_override_branch(
                simulation,
                not_claiming_name,
                period,
                {
                    "va_claims_eitc_or_low_income_credit": np.zeros(
                        (tax_unit.count,), dtype=bool
                    )
                },
            )
            tax_if_not_claiming = not_claiming_branch.calculate("va_income_tax", period)
        finally:
            if previous_not_claiming is sentinel:
                if not_claiming_branch is None:
                    simulation.branches.pop(not_claiming_name, None)
                elif (
                    not_claiming_branch is not simulation
                    and simulation.branches.get(not_claiming_name)
                    is not_claiming_branch
                ):
                    del simulation.branches[not_claiming_name]
            else:
                simulation.branches[not_claiming_name] = previous_not_claiming
        return has_choice & (tax_if_claiming < tax_if_not_claiming)
