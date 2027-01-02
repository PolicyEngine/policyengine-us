from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
    dc_tanf_earlier_sanction_rate,
    dc_tanf_parent_entries,
    dc_tanf_receives_ssi,
    dc_tanf_unrelated_child,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.work_requirement.dc_tanf_work_sanction import (
    family_sanction,
)


class dc_tanf_work_sanction_rate(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC TANF work sanction rate"
    unit = "/1"
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.19f",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.18",
        "https://dhs.dc.gov/service/temporary-cash-assistance-needy-families-tanf",
    )

    def formula(spm_unit, period, parameters):
        enrolled = spm_unit("is_tanf_enrolled", period)
        meets_work_requirements = spm_unit("dc_tanf_meets_work_requirements", period)
        rate = parameters(period).gov.states.dc.dhs.tanf.work_requirement.sanction.rate
        # An adult with an own tax return and without a child on it may be a relative,
        # who isn't in the unit by law, but the model counts that adult. The 25% that
        # the model once had from October 2026 hid a part of it. So a home keeps that
        # date if the entries leave this open and everybody is in the unit, among them
        # somebody on SSI. The same goes for a grown child who is too young to be a
        # parent of the youngest child. Countable income of that adult already takes off
        # what the model adds for them, so with such income the later date stays.
        person = spm_unit.members
        member = person("dc_tanf_is_assistance_unit_member", period)
        unrelated_child = dc_tanf_unrelated_child(person, period)
        everybody_in = ~spm_unit.any(~member & ~unrelated_child)
        receives_ssi = dc_tanf_receives_ssi(person, period)
        child = person("dc_pap_eligible_child", period)
        income = add(
            person,
            period,
            [
                "dc_tanf_earned_income_after_disregard_person",
                "dc_tanf_gross_unearned_income",
            ],
        )
        other_adult = (
            person("dc_tanf_is_possible_relative", period)
            & ~receives_ssi
            & (income <= 0)
            & person("is_tax_unit_head_or_spouse", period)
            & ~person.tax_unit.any(child)
        )
        related_child = child & ~unrelated_child
        age = person("age", period.this_year)
        youngest_age = spm_unit.min(where(related_child, age, np.inf))
        # A reported parent can be less than 15 years older than the child.
        # Keep the age proxy when the child identifies two other parents.
        old_enough, parent, others_named, _ = dc_tanf_parent_entries(
            person, period, related_child
        )
        reported_parent = reported(person, "is_parent", period.this_year) & person(
            "is_parent", period.this_year
        )
        grown_child = (
            other_adult
            & ~(reported_parent & ~others_named)
            & spm_unit.project(spm_unit.any(related_child))
            & (age < spm_unit.project(youngest_age) + PARENT_AGE_GAP)
        )
        open_question = (
            spm_unit.any(other_adult) & spm_unit.any(member & receives_ssi)
        ) | spm_unit.any(grown_child)
        earlier_rate = dc_tanf_earlier_sanction_rate(parameters, period)
        # Compare the reduced grant with the children's own payment.
        # An exempt parent outside SSI remains in their unit even if the
        # separate filer fails the work test (D.C. Code § 4-205.19g).
        caregiver = (
            member
            & ~receives_ssi
            & person("is_tax_unit_head_or_spouse", period)
            & person.tax_unit.any(related_child)
        )
        protected = (related_child & member & ~receives_ssi) | (
            caregiver & person("dc_tanf_work_requirement_exempt", period)
        )
        table = parameters(period).gov.states.dc.dhs.tanf.standard_payment
        size = min_(spm_unit.sum(protected), table.max_unit_size).astype(int)
        child_payment = table.amount[size]
        payment = spm_unit("dc_tanf_standard_payment", period) - spm_unit(
            "dc_tanf_countable_income", period
        )
        after_cut = np.round(payment.astype(np.float64) * (1 - earlier_rate), 2)
        possible_second_parent = (
            spm_unit.any(parent & receives_ssi)
            & ~spm_unit.any(parent & ~receives_ssi)
            & spm_unit.any(other_adult & old_enough & ~others_named)
        )
        advance = (
            everybody_in
            & open_question
            & ~possible_second_parent
            & (after_cut >= child_payment)
        )
        rate = where(advance, earlier_rate, rate)
        # CPS does not observe applicant-side orientation / IRP compliance. Restrict
        # the sanction proxy to enrolled recipients, where we at least observe TANF
        # participation and can use work-requirement status as a continuing-case proxy.
        sanctioned = enrolled & ~meets_work_requirements
        inferred = where(sanctioned, rate, 0)
        # An entry settles it. A sanction can also stay on a family that applies again
        # (§ 4-205.19f(f)(2)). If the model may count an adult who isn't in the unit by
        # law, the inferred cut takes off a part of that, so it stays there.
        sanction = family_sanction(spm_unit, period)
        statuses = sanction.possible_values
        ruled_out = (sanction == statuses.NONE) & ~spm_unit(
            "dc_tanf_unit_is_open", period
        )
        return select(
            [sanction == statuses.IMPOSED, ruled_out],
            [rate, 0],
            default=inferred,
        )
