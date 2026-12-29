from importlib import import_module

from policyengine_us.model_api import *

# The Oregon package name is a Python keyword.
caretaker_flags = import_module(
    "policyengine_us.variables.gov.states.or.odhs.tanf._caretakers"
).caretaker_flags


class or_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oregon Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://ch461rules.odhs.oregon.gov/rules/461-145-0080.pdf#page=2",
        "https://www.oregonlegislature.gov/bills_laws/ors/ors412.html#412.024",
        "https://oregon.public.law/rules/oar_461-155-0030",
        "https://oregon.public.law/rules/oar_461-165-0060",
    )
    defined_for = "or_tanf_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states["or"].odhs.tanf
        payment_standard = spm_unit("or_tanf_payment_standard", period)
        adjusted_income = spm_unit("or_tanf_adjusted_income", period)
        # Preserve the earlier model before July 2022. The 2014-2018
        # archives excluded state-collected support for all family types.
        if period.start >= (2022, 7, 1):
            # OAR 461-145-0080(4)(c)-(d), ORS 412.024(1): assume assignment
            # to the state. With one caretaker, support affects eligibility
            # but does not reduce the initial or ongoing grant.
            person = spm_unit.members
            _, _, _, caretakers = caretaker_flags(person, period)
            support = spm_unit.sum(max_(person("child_support_received", period), 0))
            disregard = spm_unit("or_tanf_child_support_disregard", period)
            countable = spm_unit("or_tanf_countable_income", period)
            earned = add(spm_unit, period, ["tanf_gross_earned_income"])
            counted_support = min_(
                max_(support - disregard, 0), max_(countable - earned, 0)
            )
            adjusted_income = adjusted_income - where(
                spm_unit.sum(caretakers) == 1, counted_support, 0
            )
        calculated_benefit = max_(payment_standard - adjusted_income, 0)
        capped_benefit = min_(calculated_benefit, payment_standard)
        return where(
            capped_benefit >= p.minimum_benefit,
            capped_benefit,
            0,
        )
