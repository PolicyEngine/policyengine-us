from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.fanf.eligibility._family import (
    is_dependent_child,
)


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
        # can be too high. Until this is settled, nh_fanf_uses_earlier_rules
        # keeps the family out of the rules on losses, on recent receipt and on
        # whole cents of yearly amounts. These could move its grant further from
        # the lawful amount.
        # He-W 654.04(d) settles it for a dependent child, whose SSI doesn't
        # count. A parent under 18 isn't such a child here: anybody whom an entry
        # names as a parent or, without an adult in the family, the oldest.
        person = spm_unit.members
        is_child = is_dependent_child(person, period, parameters) & ~person(
            "is_parent", period.this_year
        )
        is_on_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        return spm_unit.any(is_on_ssi & ~is_child)
