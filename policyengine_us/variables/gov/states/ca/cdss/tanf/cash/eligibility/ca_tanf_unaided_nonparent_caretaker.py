from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import without_railroad_lump_sums
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.ca_tanf_grant_before_minimum import (
    drop_cents,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.ca_tanf_pregnancy_special_need import (
    _payment_covers_month,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_is_assistance_unit_member import (
    receives_ssi_or_ssp,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_maximum_payment import (
    maximum_payment,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.income.ca_tanf_countable_income_recipient import (
    income_after_disregards,
    person_income,
)


class ca_tanf_unaided_nonparent_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Nonparent caretaker left out of the CalWORKs assistance unit"
    documentation = (
        "The family decides whether a nonparent caretaker relative is in the unit "
        "(MPP 82-828.21), and the county explains which choice gives the maximum aid "
        "(MPP 82-828.121). The model leaves the relative out unless the year's grant "
        "is larger with them. A child has one caretaker relative at a time, but a unit "
        "can have several for different children (MPP 82-808.5 and 82-824.11). No entry "
        "says who cares for which child, so the model puts at most one adult in the "
        "unit. No entry says what an unaided relative is able and willing to give the "
        "children (MPP 44-133.61), so the model counts $0."
    )
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        # PDF pages 5, 8, 17, 19-20, 36-37, 40
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=5",
        # PDF pages 48, 59, 61
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=48",
    )

    def formula(person, period, parameters):
        caretaker = person("ca_tanf_nonparent_caretaker", period)
        if not caretaker.any():
            return caretaker

        unit = person.spm_unit
        cash = parameters(period).gov.states.ca.cdss.tanf.cash
        sources = cash.income.sources
        on_ssi = receives_ssi_or_ssp(person, period)
        # The other members of such a unit are children.
        child = ~caretaker & ~on_ssi
        children = unit.sum(child).astype(int)
        own_income = [
            person_income(person, period, names)
            for names in (
                sources.earned,
                sources.db_unearned,
                [*sources.other_unearned, *sources.pension],
            )
        ]
        children_income = [unit.sum(amount * child) for amount in own_income]
        joint_income = [
            own + theirs for own, theirs in zip(own_income, children_income)
        ]
        qualifies = (
            add(without_railroad_lump_sums(person, period), period, cash.exempt) > 0
        )
        pregnant = person("is_pregnant", period)

        # MPP 89-110.23 gives the higher maximum with an unaided relative.
        higher = np.ones(person.count, dtype=bool)

        aided = np.zeros(person.count)
        unaided = np.zeros(person.count)
        for month in period.get_subperiods(MONTH):
            p = parameters(month).gov.states.ca.cdss.tanf.cash
            # MPP 44-133.1 counts an aided relative's income, and MPP 89-110.21
            # asks for a benefit of their own.
            maximum = maximum_payment(
                person, month, parameters, children + 1, qualifies
            )
            # From July 2022, ca_tanf_pregnancy_special_need pays by the month.
            covered = pregnant
            if pregnant.any() and month.start >= (2022, 7, 1):
                covered = pregnant & _payment_covers_month(person, month)
            special_need = covered * p.special_needs.pregnancy
            income = drop_cents(income_after_disregards(p.income, *joint_income))
            aided = aided + max_(maximum + special_need - income, 0)
            maximum = maximum_payment(person, month, parameters, children, higher)
            income = drop_cents(income_after_disregards(p.income, *children_income))
            unaided = unaided + where(children > 0, max_(maximum - income, 0), 0)

        # The caretaker is the one who cares for the child (MPP 82-808.2), so a
        # marked grandparent comes before other adults. MPP 82-832.1(b) and (d)
        # keep some relatives out of the unit.
        marked = caretaker & person("is_grandparent_raising_grandchild", period)
        can_join = (
            caretaker
            & (marked | ~unit.any(marked))
            & ~on_ssi
            & person("ca_tanf_immigration_status_eligible_person", period)
        )
        gain = where(can_join, aided - unaided, 0)
        joins = person.get_rank(unit.reference_entity, -gain, gain > 0) == 0
        return caretaker & ~joins
