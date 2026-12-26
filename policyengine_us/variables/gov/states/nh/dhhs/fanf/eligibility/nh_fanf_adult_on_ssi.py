from policyengine_us.model_api import *


class nh_fanf_adult_on_ssi(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Hampshire FANF family with an adult on SSI"
    definition_period = MONTH
    reference = (
        "https://gc.nh.gov/rsa/html/xii/167/167-79.htm",
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
    )
    defined_for = StateCode.NH

    def formula(spm_unit, period, parameters):
        # It is open who belongs to the assistance group of such a family.
        # RSA 167:79 II puts parents in it, and He-W 654.04(c) counts their SSI.
        # But He-W 658.01(p) speaks of a casehead "prohibited from receiving
        # FANF financial assistance due to the receipt of SSI". The model counts
        # the adult in the family's size and doesn't count the SSI, so its grant
        # can be too high. Until this is settled, the variables that read this
        # one keep the family out of the rules on losses, on recent receipt and
        # on whole cents of yearly amounts. These could move its grant further
        # from the lawful amount.
        # He-W 654.04(d) settles it for a dependent child, whose SSI doesn't
        # count.
        person = spm_unit.members
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        age_limit = where(
            person("is_in_secondary_school", period.this_year),
            p.student,
            p.non_student,
        )
        is_dependent_child = (person("age", period.this_year) < age_limit) & ~person(
            "is_tax_unit_head_or_spouse", period.this_year
        )
        is_on_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        return spm_unit.any(is_on_ssi & ~is_dependent_child)
