from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.gac.dc_gac_countable_resources import (
    dc_cash_assets,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    dc_tanf_parent_entries,
    dc_tanf_receives_ssi,
    dc_tanf_unrelated_child,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.eligibility.dc_tanf_demographic_eligible_person import (
    pregnancy_window,
)

# With more adults who may be relatives, the grant can be further from the law than
# no grant at all.
MOST_POSSIBLE_RELATIVES = 3


def enters_other_cash_aid(spm_unit, period):
    """Whether an amount of GAC or POWER above zero is entered for the month.

    Such an entry shows a child who can't get TANF (§ 4-205.05a(a)), or a family
    that gets POWER in its place (§ 4-205.72(d)(1)). A calculated amount shows
    neither, and POWER's own formula reads dc_tanf. Core gives units without an entry
    a zero, so one family's entry never counts for another.
    """
    entered = np.zeros(spm_unit.count, dtype=bool)
    for program in ("dc_gac", "dc_power"):
        if has_input_for_period(spm_unit.simulation, program, period):
            entered = entered | (spm_unit(program, period) > 0)
    return entered


class dc_tanf_applicant_needs_no_hours(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Can get DC TANF as an applicant without a test of work hours"
    definition_period = MONTH
    defined_for = StateCode.DC
    documentation = (
        "The Code asks an applicant for an assessment and an orientation, not for "
        "hours of work. False where the entries leave open who is in the unit, whose "
        "income counts, when a woman without a child is due or which cash aid the "
        "family gets. The model's test of paid hours decides there."
    )
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.19b#(a)(2)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.11#(b)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(a)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72#(d)",
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA-Policy-Manual-Combined-Revised-2.pdf#page=129",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        member = person("dc_tanf_is_assistance_unit_member", period)
        receives_ssi = dc_tanf_receives_ssi(person, period)

        # POWER pays such a family the same amount. Its test of other benefits is
        # yearly, so one month of TANF would take POWER away for all twelve. The
        # yearly read of the list is the one that POWER makes.
        listed = parameters(period).gov.states.dc.dhs.power.disqualifying_benefits
        others = [name for name in listed if name != "dc_tanf"]
        can_get_power = any_month(
            spm_unit, year, ["dc_power_head_or_spouse_eligible"]
        ) & (add(spm_unit, year, others) <= 0)

        # The Code counts the income and savings of a parent on SSI who is outside the
        # unit (§ 4-205.11(b)). The model leaves them out in some homes.
        has_means = (
            (person("dc_tanf_gross_earned_income", period) > 0)
            | (person("dc_tanf_gross_unearned_income", period) > 0)
            | (dc_cash_assets(person, period) > 0)
        )
        child = person("dc_pap_eligible_child", period)
        means_left_out = spm_unit.any(receives_ssi & ~member & ~child & has_means)

        # Without a related child at home, a pregnant woman gets TANF only when she is
        # due within four months (ESA Policy Manual, part IV, 6.3). The yearly
        # is_pregnant doesn't tell when that is.
        related_child = child & ~dc_tanf_unrelated_child(person, period)
        _, due = pregnancy_window(person, period)
        dated_applicant = (
            due
            & member
            & person("is_pregnant", year)
            & person("dc_tanf_immigration_status_eligible_person", period)
        )
        undated_pregnancy = ~spm_unit.any(related_child | dated_applicant)

        # The grant for a unit with a possible relative can be too high. Without
        # countable income it's still nearer to the law than nothing. An adult who
        # claims the child is one too if the child's parent ids name other people.
        _, _, others_named, _ = dc_tanf_parent_entries(person, period, related_child)
        relatives = spm_unit.sum(
            member & (person("dc_tanf_is_possible_relative", period) | others_named)
        )
        nearer_than_nothing = (
            ~spm_unit.any(member & receives_ssi)
            & (relatives <= MOST_POSSIBLE_RELATIVES)
            & (spm_unit("dc_tanf_countable_income", period) <= 0)
        )
        unit_unsettled = spm_unit("dc_tanf_unit_is_open", period) & ~nearer_than_nothing
        return ~(
            can_get_power
            | means_left_out
            | undated_pregnancy
            | unit_unsettled
            | enters_other_cash_aid(spm_unit, period)
        )
