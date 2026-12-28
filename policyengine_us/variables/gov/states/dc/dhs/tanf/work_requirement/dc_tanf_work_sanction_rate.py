from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
    dc_tanf_earlier_sanction_rate,
    dc_tanf_receives_ssi,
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
        gac_child = person("dc_gac_eligible_child", period)
        everybody_in = ~spm_unit.any(~member & ~gac_child)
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
        related_child = child & ~gac_child
        age = person("age", period.this_year)
        youngest_age = spm_unit.min(where(related_child, age, np.inf))
        grown_child = (
            other_adult
            & spm_unit.project(spm_unit.any(related_child))
            & (age < spm_unit.project(youngest_age) + PARENT_AGE_GAP)
        )
        open_question = (
            spm_unit.any(other_adult) & spm_unit.any(member & receives_ssi)
        ) | spm_unit.any(grown_child)
        earlier_rate = dc_tanf_earlier_sanction_rate(parameters, period)
        rate = where(everybody_in & open_question, earlier_rate, rate)
        # CPS does not observe applicant-side orientation / IRP compliance. Restrict
        # the sanction proxy to enrolled recipients, where we at least observe TANF
        # participation and can use work-requirement status as a continuing-case proxy.
        sanctioned = enrolled & ~meets_work_requirements
        return where(sanctioned, rate, 0)
