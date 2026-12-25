from policyengine_us.model_api import *


class ga_caps_grandparents_raising_grandchildren(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Georgia CAPS Grandparents Raising Grandchildren priority group"
    definition_period = MONTH
    defined_for = StateCode.GA
    reference = (
        "https://caps.decal.ga.gov/assets/downloads/CAPS/07-CAPS_Policy-Priority%20Groups.pdf#page=8",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1210/#basic-eligibility-criteria",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ga.decal.caps.priority_groups
        person = spm_unit.members
        # CAPS/00-7, 7.13 covers parents in the DFCS Grandparents Raising
        # Grandchildren program, and the model can't see who is enrolled in it. DFCS
        # TANF Policy 1210 limits that program to a grandparent raising a grandchild
        # who receives TANF cash assistance for the child and is 55 or older or has
        # a disability. The age or disability of the grandparent's spouse counts as
        # well. is_tanf_enrolled stands in for the cash assistance. The program's own
        # income limit, 160% of the poverty guideline, isn't modeled.
        age_or_disability = (
            person("age", period.this_year) >= p.grandparent_age
        ) | person("is_disabled", period.this_year)
        grandparent = person("is_grandparent_raising_grandchild", period.this_year)
        qualifying_grandparent = grandparent & person.marital_unit.any(
            age_or_disability
        )
        return spm_unit.any(qualifying_grandparent) & spm_unit(
            "is_tanf_enrolled", period
        )
